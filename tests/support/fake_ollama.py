"""An Ollama that answers with a recorded output. No model runs in these tests."""

from __future__ import annotations

import json
import threading
import time
from collections.abc import Callable, Iterator

import httpx

MODEL = "qwen3.5:4b"


def claim(sentence: str, passage: int = 1, **place: str) -> dict:
    empty = {"ligne": "", "groupe": "", "colonne": "", "valeur": ""}
    return {"passage": passage, **empty, **place, "phrase": sentence}


def output(*claims: dict, abstention: str = "aucune", part: str = "") -> str:
    return json.dumps(
        {"affirmations": claims, "abstention": abstention, "partie_sans_reponse": part}
    )


class FakeOllama(httpx.BaseTransport):
    def __init__(self, text: str = output(claim("Le modèle lit un seul mot à la fois."))) -> None:
        self.text = text
        self.models = [MODEL]
        self.is_down = False
        self.is_slow = False
        self.reason = "stop"
        self.requests: list[dict] = []
        self.pace = 0.0  # seconds between two pieces of the text
        self.script: Callable[[str], str] | None = None  # a recorded output for each question
        self.hold = threading.Event()  # cleared: the model is still thinking
        self.hold.set()

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        if self.is_down:
            raise httpx.ConnectError("refused", request=request)
        if request.url.path == "/api/tags":
            return httpx.Response(200, json={"models": [{"name": name} for name in self.models]})
        assert request.url.path == "/api/chat"
        self.requests.append(json.loads(request.read()))
        if self.is_slow:
            raise httpx.ReadTimeout("nothing came", request=request)
        if self.script:
            self.text = self.script(self.requests[-1]["messages"][-1]["content"])
        return httpx.Response(200, stream=_Lines(self))


class _Lines(httpx.SyncByteStream):
    def __init__(self, owner: FakeOllama) -> None:
        self._owner = owner

    def __iter__(self) -> Iterator[bytes]:
        text = self._owner.text
        size = max(1, len(text) // (40 if self._owner.pace else 2))
        for start in range(0, len(text), size):
            piece = text[start : start + size]
            yield _line({"message": {"content": piece}, "done": False})
            self._owner.hold.wait(10)
            time.sleep(self._owner.pace)
        yield _line(
            {
                "message": {"content": ""},
                "done": True,
                "done_reason": self._owner.reason,
                "prompt_eval_count": 900,
                "eval_count": 80,
            }
        )


def _line(part: dict) -> bytes:
    return json.dumps(part).encode() + b"\n"
