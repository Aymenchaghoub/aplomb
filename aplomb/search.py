"""Find the passages of one article that are closest to a question. Nothing is written here."""

from __future__ import annotations

import logging
import re
import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from aplomb.encoder import Encoder, ModelStore
from aplomb.errors import AplombError, Cancelled
from aplomb.library import Library

log = logging.getLogger(__name__)
SHOWN = 5
FEWEST_WORDS = 8


def searchable(passage: dict) -> bool:
    """Leave out the references, and what is no sentence: a link, a formula, a figure label."""
    if passage["kind"] == "table":
        return True
    text = re.sub(r"\S*(?:https?:|www\.)\S*", " ", passage["text"])
    is_sentence = len(re.findall(r"[^\W\d_]{2,}", text)) >= FEWEST_WORDS
    return passage["kind"] != "reference" and is_sentence


def texts_of(passage: dict, encoder: Encoder) -> Iterator[str]:
    """What is compared with the question. A long passage gives several texts, never a cut one.

    A table is found by its caption, and by its caption with some of its rows.
    """
    yield from _split(passage["text"], encoder)
    table = passage["table"]
    if not table or not table["rows"]:
        return
    names = [
        " ".join(part for part in (column["group"], column["name"]) if part)
        for column in table["columns"]
    ]
    caption = passage["text"]
    if not encoder.fits(f"{caption}\n{caption}"):
        caption = passage["text"][:200]  # a reminder: the whole caption has its own text
    block = caption
    for row in table["rows"]:
        cells = ", ".join(
            f"{names[cell['column']]} {cell['text']}"
            for cell in row["cells"]
            if cell["column"] >= 0
        )
        line = f"{row['label']}: {cells}"
        if block != caption and not encoder.fits(f"{block}\n{line}"):
            yield block
            block = caption
        block = f"{block}\n{line}"
        if not encoder.fits(block):
            yield from _split(line, encoder)
            block = caption
    if block != caption:
        yield block


def _split(text: str, encoder: Encoder) -> Iterator[str]:
    if encoder.fits(text):
        yield text
        return
    words = text.split(" ")
    if len(words) == 1:
        middle = len(text) // 2
        halves = text[:middle], text[middle:]
    else:
        middle = len(words) // 2
        halves = " ".join(words[:middle]), " ".join(words[middle:])
    for half in halves:
        yield from _split(half, encoder)


class Searcher:
    def __init__(self, library: Library, store: ModelStore) -> None:
        self._library = library
        self._store = store
        self._turn = threading.Lock()
        self._stopping = threading.Event()
        self._worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="index")

    def close(self) -> None:
        self._stopping.set()
        self._worker.shutdown(wait=True, cancel_futures=True)

    def prepare(self, article_id: int | None = None) -> None:
        """Index in the background, so that the first question does not wait. All, by default."""
        if not self._store.is_ready or self._stopping.is_set():
            return
        if article_id is not None:
            self._worker.submit(self._prepare, article_id)
            return
        for article in self._library.articles():
            self._worker.submit(self._prepare, article["id"])

    def _prepare(self, article_id: int) -> None:
        try:
            self._index(article_id, self._store.encoder())
        except (AplombError, Cancelled):
            pass  # deleted meanwhile, or the application stops: the next question will do it
        except Exception:
            log.exception("article %s not indexed", article_id)

    def _index(self, article_id: int, encoder: Encoder) -> None:
        key = encoder.model.key
        with self._turn:
            if self._library.is_indexed(article_id, key):
                return
            owners, texts = [], []
            for passage in self._library.passages(article_id):
                if searchable(passage):
                    for text in texts_of(passage, encoder):
                        owners.append(passage["id"])
                        texts.append(text)
            vectors = encoder.passages(texts, self._stopping) if texts else []
            rows = [
                (owner, vector.tobytes()) for owner, vector in zip(owners, vectors, strict=True)
            ]
            self._library.save_vectors(article_id, key, rows)

    def search(self, article_id: int, question: str) -> list[dict]:
        """The closest passages, the best one first. They may not answer the question."""
        self._library.article(article_id)
        encoder = self._store.encoder()
        question = " ".join(question.split())
        if encoder.length(encoder.model.query_prefix + question) > encoder.model.max_tokens:
            raise AplombError(
                "question_too_long", "Ta question est trop longue. Garde seulement l’essentiel."
            )
        try:
            self._index(article_id, encoder)
        except Cancelled as error:
            raise AplombError("stopping", "Aplomb est en train de s’arrêter.") from error
        self._library.remember_question(article_id, question)
        rows = self._library.vectors(article_id, encoder.model.key)
        if not rows:
            return []
        matrix = np.stack([np.frombuffer(vector, dtype=np.float32) for _, vector in rows])
        best: dict[int, float] = {}
        for (owner, _), score in zip(rows, matrix @ encoder.question(question), strict=True):
            best[owner] = max(best.get(owner, -1.0), float(score))
        chosen = sorted(best, key=lambda owner: -best[owner])[:SHOWN]
        found = {passage["id"]: passage for passage in self._library.passages(article_id)}
        return [found[owner] for owner in chosen if owner in found]
