"""Find the passages of one article that are closest to a question. Nothing is written here."""

from __future__ import annotations

import logging
import math
import re
import threading
from collections.abc import Iterable, Iterator, Mapping
from concurrent.futures import ThreadPoolExecutor

import numpy as np

from aplomb.encoder import Encoder, ModelStore, Reranker
from aplomb.errors import AplombError, Cancelled
from aplomb.library import Library

log = logging.getLogger(__name__)
SHOWN = 5
CANDIDATES = 20  # read a second time with the question: about half a second
FEWEST_WORDS = 8
FIGURES = 0.25  # share of the words of a paragraph that hold a digit, when it is a table
LONGEST_CAPTION = 200  # as a reminder: the whole caption has its own text
# To change with what `texts_of` gives: the articles already imported are then indexed again.
INDEX = "titles"
_NUMBER = re.compile(r"^(?:(?:[A-Z]|\d+)(?:\.\d+)*|[IVX]+)\.?\s+")


def searchable(passage: dict) -> bool:
    """Leave out the references, and what is no sentence: a link, a formula, a figure label."""
    if passage["kind"] == "table":
        return True
    text = re.sub(r"\S*(?:https?:|www\.)\S*", " ", passage["text"])
    is_sentence = len(re.findall(r"[^\W\d_]{2,}", text)) >= FEWEST_WORDS
    return passage["kind"] != "reference" and is_sentence


def contexts(passages: Mapping[int, dict]) -> dict[int, str]:
    """What each passage does not say about itself: the title of its section, without its number.

    When a table is not understood, its content is a paragraph of figures beside its caption:
    this paragraph gets the caption instead.
    """
    owners = list(passages)
    found = {}
    for place, owner in enumerate(owners):
        near = [passages[one] for one in owners[place + 1 : place + 2] + owners[:place][-1:]]
        found[owner] = _caption(passages[owner], near) or _title(passages[owner]["section"])
    return found


def _title(section: str | None) -> str:
    if not section or "=" in section:  # a large formula can be read as a title
        return ""
    return _NUMBER.sub("", section)


def _caption(passage: dict, near: list[dict]) -> str:
    words = passage["text"].split()
    figures = sum(any(c.isdigit() for c in word) for word in words)
    if passage["kind"] != "paragraph" or figures < FIGURES * len(words):
        return ""
    captions = [
        one
        for one in near
        if one["kind"] == "table"
        and one["page"] == passage["page"]
        and not (one["table"] and one["table"]["rows"])
    ]
    if not captions:
        return ""
    # Some articles print the caption above the table, others below.
    return min(captions, key=lambda one: _gap(one, passage))["text"][:LONGEST_CAPTION]


def _gap(one: dict, other: dict) -> float:
    """The space between two passages of a page, whatever the direction of the page."""
    (left, top, right, bottom), (x0, y0, x1, y1) = _area(one), _area(other)
    return max(left - x1, x0 - right, top - y1, y0 - bottom)


def _area(passage: dict) -> tuple[float, float, float, float]:
    x0, y0, x1, y1 = zip(*passage["rects"], strict=True)
    return min(x0), min(y0), max(x1), max(y1)


def texts_of(passage: dict, encoder: Encoder, context: str = "") -> Iterator[str]:
    """What is compared with the question. A long passage gives several texts, never a cut one.

    Each one starts with its context, unless it would then be too long.
    """
    for text in _parts(passage, encoder):
        whole = f"{context}. {text}"
        yield whole if context and encoder.fits(whole) else text


def _parts(passage: dict, encoder: Encoder) -> Iterator[str]:
    """A table is found by its caption, and by its caption with some of its rows."""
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
        caption = passage["text"][:LONGEST_CAPTION]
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


def in_order(scores: dict[int, float]) -> list[int]:
    return sorted(scores, key=lambda owner: -scores[owner])


def best_scores(owners: list[int], scores: Iterable[float]) -> dict[int, float]:
    """A passage is worth its best text."""
    best: dict[int, float] = {}
    for owner, score in zip(owners, scores, strict=True):
        best[owner] = max(best.get(owner, -math.inf), float(score))
    return best


def read_again(
    question: str,
    order: list[int],
    passages: Mapping[int, dict],
    encoder: Encoder,
    reranker: Reranker,
) -> list[int]:
    """Put the first passages in a better order, by reading the question beside each of them."""
    context = contexts(passages)
    owners, texts = [], []
    for owner in order[:CANDIDATES]:
        for text in texts_of(passages[owner], encoder, context[owner]):
            owners.append(owner)
            texts.append(text)
    if not texts:
        return order
    return in_order(best_scores(owners, reranker.scores(question, texts))) + order[CANDIDATES:]


def to_index(passages: Mapping[int, dict], encoder: Encoder) -> tuple[list[int], list[str]]:
    """The texts of an article, and the passage each of them comes from."""
    context = contexts(passages)
    owners, texts = [], []
    for owner, passage in passages.items():
        if searchable(passage):
            for text in texts_of(passage, encoder, context[owner]):
                owners.append(owner)
                texts.append(text)
    return owners, texts


def _index_key(encoder: Encoder) -> str:
    return f"{encoder.model.key}+{INDEX}"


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
        key = _index_key(encoder)
        if self._library.is_indexed(article_id, key):
            return  # without waiting for the article being indexed
        with self._turn:
            if self._library.is_indexed(article_id, key):
                return
            passages = {one["id"]: one for one in self._library.passages(article_id)}
            owners, texts = to_index(passages, encoder)
            vectors = encoder.passages(texts, self._stopping) if texts else []
            rows = [
                (owner, vector.tobytes()) for owner, vector in zip(owners, vectors, strict=True)
            ]
            self._library.save_vectors(article_id, key, rows)

    def search(self, article_id: int, question: str) -> list[dict]:
        """The closest passages, the best one first. They may not answer the question."""
        self._library.article(article_id)
        encoder, reranker = self._store.models()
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
        rows = self._library.vectors(article_id, _index_key(encoder))
        if not rows:
            return []
        matrix = np.stack([np.frombuffer(vector, dtype=np.float32) for _, vector in rows])
        found = {passage["id"]: passage for passage in self._library.passages(article_id)}
        scores = best_scores([owner for owner, _ in rows], matrix @ encoder.question(question))
        order = [owner for owner in in_order(scores) if owner in found]
        order = read_again(question, order, found, encoder, reranker)
        return [found[owner] for owner in order[:SHOWN]]
