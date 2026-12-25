"""The optional writer: a small model run by Ollama, on this machine. Aplomb works without it."""

from __future__ import annotations

import json
import logging
import threading
from collections.abc import Callable
from urllib.parse import urlsplit

import httpx

from aplomb.errors import AplombError, Cancelled

log = logging.getLogger(__name__)
LOCAL = {"127.0.0.1", "localhost", "::1"}
LONGEST_ANSWER = 900  # tokens: about ten sentences with their references
CONTEXT = 8192


class WriterError(AplombError):
    """The writer gave nothing usable. The passages stay readable."""

    status = 503

    def __init__(self, reason: str, answered: bool = False, is_slow: bool = False) -> None:
        message = "Le modèle de rédaction ne répond pas."
        if answered:
            message = "La rédaction n’a pas fourni de réponse exploitable."
        if is_slow:
            message = (
                "Le modèle de rédaction est trop lent : rien n’est arrivé pendant 3 minutes. "
                "Aplomb a arrêté d’attendre."
            )
        super().__init__("writer_failed", message)
        self.reason = reason  # for the traces


class Ollama:
    def __init__(
        self,
        address: str,
        model: str,
        allow_remote: bool = False,
        transport: httpx.BaseTransport | None = None,
        longest_wait: float = 180,
    ) -> None:
        parts = urlsplit(address)
        self.model = model
        # The passages and the question are sent there: never away from this machine by accident.
        self.is_local = parts.hostname in LOCAL
        self.is_allowed = parts.scheme in {"http", "https"} and (self.is_local or allow_remote)
        self._longest_wait = longest_wait
        self._http = httpx.Client(
            base_url=address if self.is_allowed else "http://127.0.0.1",
            timeout=httpx.Timeout(longest_wait, connect=2),
            # One connection for each request: cutting it is the only way to stop the model.
            limits=httpx.Limits(max_keepalive_connections=0),
            transport=transport,
            trust_env=False,  # a proxy would carry the text away
            follow_redirects=False,
        )

    def close(self) -> None:
        self._http.close()

    def state(self) -> str:
        """« refused », « absent », « no_model » or « ready »."""
        if not self.is_allowed:
            return "refused"
        try:
            answer = self._http.get("/api/tags", timeout=2)
            answer.raise_for_status()
            names = {model["name"] for model in answer.json()["models"]}
        except (httpx.HTTPError, ValueError, KeyError, TypeError):
            return "absent"
        wanted = self.model if ":" in self.model else f"{self.model}:latest"
        return "ready" if wanted in names else "no_model"

    def write(
        self,
        instructions: str,
        content: str,
        shape: dict,
        cancelled: threading.Event,
        on_progress: Callable[[int], None] = lambda pieces: None,
    ) -> tuple[str, dict]:
        """The raw text of the model, and what it cost. Leaving the stream stops the computation."""
        if not self.is_allowed:
            raise WriterError("adresse refusée")
        body = {
            "model": self.model,
            "messages": [
                {"role": "system", "content": instructions},
                {"role": "user", "content": content},
            ],
            "format": shape,
            "stream": True,
            "think": False,
            "keep_alive": "5m",
            "options": {
                "temperature": 0,
                "seed": 7,
                "num_ctx": CONTEXT,
                "num_predict": LONGEST_ANSWER,
            },
        }
        pieces: list[str] = []
        finished = threading.Event()
        streams: list = []

        def trace(event: str, info: dict) -> None:
            if event == "connection.connect_tcp.complete":
                streams.append(info["return_value"])

        # It starts before the request: the first line of the answer may take minutes to come.
        watcher = threading.Thread(
            target=_cut_when, args=(streams, cancelled, finished), daemon=True
        )
        watcher.start()
        try:
            with self._http.stream(
                "POST", "/api/chat", json=body, extensions={"trace": trace}
            ) as response:
                if response.status_code != 200:
                    raise WriterError(f"code {response.status_code}")
                for line in response.iter_lines():
                    if cancelled.is_set():
                        raise Cancelled
                    if not line:
                        continue
                    part = json.loads(line)
                    if "error" in part:
                        raise WriterError(str(part["error"])[:200])
                    pieces.append(part["message"]["content"])
                    on_progress(len(pieces))
                    if part.get("done"):
                        return "".join(pieces), _cost(part)
        except (httpx.HTTPError, httpx.StreamError, ValueError, KeyError, TypeError) as error:
            if cancelled.is_set():
                raise Cancelled from error
            is_slow = isinstance(error, httpx.ReadTimeout)
            raise WriterError(type(error).__name__, is_slow=is_slow) from error
        finally:
            finished.set()
            watcher.join()
        if cancelled.is_set():
            raise Cancelled
        raise WriterError("réponse interrompue")


def _cut_when(streams: list, cancelled: threading.Event, finished: threading.Event) -> None:
    """Nothing arrives while the model reads the passages: do not wait for its first word."""
    while not finished.wait(0.2):
        if cancelled.is_set():
            for stream in streams:
                _shut(stream.get_extra_info("socket"))


def _shut(socket) -> None:
    try:
        socket.shutdown(2)
    except OSError:
        pass  # already closed


def _cost(part: dict) -> dict:
    seconds = 1_000_000_000
    return {
        "reason": part.get("done_reason"),
        "tokens_read": part.get("prompt_eval_count"),
        "tokens_written": part.get("eval_count"),
        "seconds_loading": round(part.get("load_duration", 0) / seconds, 1),
        "seconds_reading": round(part.get("prompt_eval_duration", 0) / seconds, 1),
        "seconds_writing": round(part.get("eval_duration", 0) / seconds, 1),
        "seconds": round(part.get("total_duration", 0) / seconds, 1),
    }
