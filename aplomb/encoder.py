"""The multilingual encoder: downloaded once on demand, checked, then used without network.

It turns a French question and English passages into vectors that can be compared (ADR 0002).
"""

from __future__ import annotations

import hashlib
import logging
import shutil
import threading
from collections.abc import Callable, Sequence
from dataclasses import dataclass
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx
import numpy as np
import onnxruntime
from tokenizers import Tokenizer

from aplomb.errors import AplombError, Cancelled, UnavailableError

log = logging.getLogger(__name__)
BATCH = 8


@dataclass(frozen=True)
class ModelFile:
    name: str
    path: str
    size: int
    sha256: str


@dataclass(frozen=True)
class Model:
    """One exact revision of an encoder, with the fingerprint of its files."""

    name: str
    revision: str
    licence: str
    files: tuple[ModelFile, ...]
    query_prefix: str = "query: "
    passage_prefix: str = "passage: "
    max_tokens: int = 512

    @property
    def key(self) -> str:
        """What the stored vectors depend on. A change makes them all obsolete."""
        return f"{self.name}@{self.revision[:12]}"

    @property
    def size(self) -> int:
        return sum(file.size for file in self.files)

    def url(self, file: ModelFile) -> str:
        return f"https://huggingface.co/{self.name}/resolve/{self.revision}/{file.path}"


E5_SMALL = Model(
    name="intfloat/multilingual-e5-small",
    revision="614241f622f53c4eeff9890bdc4f31cfecc418b3",
    licence="MIT",
    files=(
        ModelFile(
            "tokenizer.json",
            "tokenizer.json",
            17_082_730,
            "0b44a9d7b51c3c62626640cda0e2c2f70fdacdc25bbbd68038369d14ebdf4c39",
        ),
        ModelFile(
            "model.onnx",
            "onnx/model.onnx",
            470_268_510,
            "ca456c06b3a9505ddfd9131408916dd79290368331e7d76bb621f1cba6bc8665",
        ),
    ),
)


class Encoder:
    """Vectors of length one: their product is the closeness of two texts."""

    def __init__(self, folder: Path, model: Model) -> None:
        self.model = model
        self._tokenizer = Tokenizer.from_file(str(folder / "tokenizer.json"))
        # Nothing is cut in silence: the caller splits what is too long.
        self._tokenizer.no_truncation()
        self._tokenizer.no_padding()
        options = onnxruntime.SessionOptions()
        # Give the memory back after a computation: about 200 MB less while the reader reads.
        options.enable_cpu_mem_arena = False
        options.enable_mem_pattern = False
        self._session = onnxruntime.InferenceSession(
            str(folder / "model.onnx"), options, providers=["CPUExecutionProvider"]
        )
        self._inputs = {item.name for item in self._session.get_inputs()}

    def length(self, text: str) -> int:
        return len(self._tokenizer.encode(text).ids)

    def question(self, text: str) -> np.ndarray:
        return self._encode([self.model.query_prefix + text])[0]

    def passages(
        self, texts: Sequence[str], cancelled: threading.Event | None = None
    ) -> np.ndarray:
        return self._encode([self.model.passage_prefix + text for text in texts], cancelled)

    def fits(self, text: str) -> bool:
        return self.length(self.model.passage_prefix + text) <= self.model.max_tokens

    def _encode(self, texts: Sequence[str], cancelled: threading.Event | None = None) -> np.ndarray:
        encodings = [self._tokenizer.encode(text) for text in texts]
        longest = max((len(e.ids) for e in encodings), default=0)
        if longest > self.model.max_tokens:
            raise ValueError(f"a text has {longest} tokens, the encoder reads fewer")
        vectors: dict[int, np.ndarray] = {}
        # Texts of similar length together: less padding to compute.
        order = sorted(range(len(texts)), key=lambda i: len(encodings[i].ids))
        for start in range(0, len(order), BATCH):
            if cancelled and cancelled.is_set():
                raise Cancelled
            batch = order[start : start + BATCH]
            width = max(len(encodings[i].ids) for i in batch)
            ids = np.zeros((len(batch), width), dtype=np.int64)
            mask = np.zeros_like(ids)
            for row, i in enumerate(batch):
                ids[row, : len(encodings[i].ids)] = encodings[i].ids
                mask[row, : len(encodings[i].ids)] = 1
            feed = {
                "input_ids": ids,
                "attention_mask": mask,
                "token_type_ids": np.zeros_like(ids),
            }
            hidden = self._session.run(
                None, {name: value for name, value in feed.items() if name in self._inputs}
            )[0]
            pooled = self._pool(hidden, mask)
            norms = np.linalg.norm(pooled, axis=1, keepdims=True)
            for i, vector in zip(batch, pooled / np.maximum(norms, 1e-9), strict=True):
                vectors[i] = vector.astype(np.float32)
        return np.stack([vectors[i] for i in range(len(texts))])

    def _pool(self, hidden: np.ndarray, mask: np.ndarray) -> np.ndarray:
        """One vector for a text: the mean of its tokens, as E5 was trained."""
        weights = mask[:, :, None].astype(np.float32)
        return (hidden * weights).sum(axis=1) / weights.sum(axis=1)


class ModelStore:
    """The files of the encoder on this machine, and their download."""

    def __init__(
        self,
        folder: Path,
        model: Model = E5_SMALL,
        transport: httpx.BaseTransport | None = None,
        on_ready: Callable[[], None] = lambda: None,
    ) -> None:
        self.model = model
        self._folder = folder / model.key.replace("/", "--")
        self._partial = folder / "partial"
        self._http = httpx.Client(
            headers={"User-Agent": "Aplomb/1.0", "Accept-Encoding": "identity"},
            timeout=30,
            transport=transport,
            follow_redirects=False,
        )
        self._on_ready = on_ready
        self._guard = threading.Lock()
        self._loading = threading.Lock()
        self._encoder: Encoder | None = None
        self._cancelled = threading.Event()
        self._worker: threading.Thread | None = None
        self._done = 0
        self._error: str | None = None
        shutil.rmtree(self._partial, ignore_errors=True)
        self._state = "ready" if self._is_complete() else "absent"

    def close(self) -> None:
        self._cancelled.set()
        if self._worker:
            self._worker.join()
        self._http.close()

    @property
    def is_ready(self) -> bool:
        return self._state == "ready"

    def _is_complete(self) -> bool:
        return all((self._folder / file.name).is_file() for file in self.model.files)

    def status(self) -> dict:
        with self._guard:
            return {
                "state": self._state,  # absent, downloading, ready
                "name": self.model.name,
                "licence": self.model.licence,
                "source": "huggingface.co",
                "done": self._done,
                "total": self.model.size,
                "error": self._error,
            }

    def start(self) -> dict:
        with self._guard:
            if self._state == "absent":
                self._state, self._done, self._error = "downloading", 0, None
                self._cancelled.clear()
                self._worker = threading.Thread(target=self._run, name="model", daemon=True)
                self._worker.start()
        return self.status()

    def cancel(self) -> dict:
        self._cancelled.set()
        if self._worker and self._worker is not threading.current_thread():
            self._worker.join(timeout=5)
        return self.status()

    def _run(self) -> None:
        state, error = "absent", None
        try:
            self._partial.mkdir(parents=True, exist_ok=True)
            for file in self.model.files:
                self._download(file)
            shutil.rmtree(self._folder, ignore_errors=True)
            self._partial.rename(self._folder)
            state = "ready"
        except Cancelled:
            pass
        except AplombError as failure:
            error = failure.message
        except httpx.HTTPError as failure:
            log.warning("model download failed: %s", type(failure).__name__)
            error = "Le téléchargement s’est arrêté. Vérifie ta connexion, puis recommence."
        except OSError:
            log.exception("model not stored")
            error = "Le modèle n’a pas pu être enregistré. Vérifie la place libre sur le disque."
        finally:
            shutil.rmtree(self._partial, ignore_errors=True)
            with self._guard:
                self._state, self._error = state, error
        if state == "ready":
            self._on_ready()

    def _download(self, file: ModelFile) -> None:
        url = self.model.url(file)
        digest = hashlib.sha256()
        size = 0
        for _ in range(5):
            with self._http.stream("GET", url) as response:
                if response.is_redirect:
                    url = urljoin(url, response.headers["location"])
                    host = urlsplit(url).hostname or ""
                    is_known = f".{host}".endswith((".huggingface.co", ".hf.co"))
                    if urlsplit(url).scheme != "https" or not is_known:
                        raise _refused()
                    continue
                if response.status_code != 200:
                    raise _refused()
                with (self._partial / file.name).open("wb") as target:
                    for chunk in response.iter_bytes(1024 * 1024):
                        if self._cancelled.is_set():
                            raise Cancelled
                        size += len(chunk)
                        if size > file.size:
                            raise _refused()
                        digest.update(chunk)
                        target.write(chunk)
                        with self._guard:
                            self._done += len(chunk)
            if digest.hexdigest() != file.sha256:
                raise _refused()
            return
        raise _refused()

    def encoder(self) -> Encoder:
        """The encoder, loaded at its first use. Its files are checked again each time."""
        with self._loading:
            if self._encoder is None:
                if not self.is_ready:
                    raise UnavailableError(
                        "no_encoder",
                        "La recherche a besoin d’un modèle de langue, à télécharger une seule "
                        "fois. La lecture marche sans lui.",
                    )
                if not all(self._is_intact(file) for file in self.model.files):
                    shutil.rmtree(self._folder, ignore_errors=True)
                    with self._guard:
                        self._state = "absent"
                    raise UnavailableError(
                        "encoder_changed",
                        "Les fichiers du modèle de recherche ont été modifiés. Aplomb les a "
                        "supprimés : télécharge-les de nouveau.",
                    )
                self._encoder = Encoder(self._folder, self.model)
            return self._encoder

    def _is_intact(self, file: ModelFile) -> bool:
        path = self._folder / file.name
        if not path.is_file() or path.stat().st_size != file.size:
            return False
        with path.open("rb") as content:
            return hashlib.file_digest(content, "sha256").hexdigest() == file.sha256


def _refused() -> AplombError:
    return AplombError(
        "model_refused",
        "Le fichier reçu n’est pas le modèle attendu. Rien n’a été gardé. Recommence plus tard.",
    )
