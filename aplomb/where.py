"""« Où est ce chiffre ? »: every place where the article prints a number.

No model is needed. A doubtful reading is listed as doubtful: it is never shown as found.
"""

from __future__ import annotations

import re

from aplomb.control import doubtful_at, may_be_read, rects_of, sentences
from aplomb.errors import AplombError
from aplomb.figures import Figure, figures

MOST = 60


class NotOneNumberError(AplombError):
    status = 422

    def __init__(self) -> None:
        super().__init__("not_one_number", "Écris un seul nombre, par exemple 41,8 ou 90 %.")


def places(text: str, passages: list[dict]) -> dict:
    """The places in reading order. ``total`` also counts the ones left out of the list."""
    wanted = _number(text)
    found = [place for passage in passages for place in _in_passage(wanted, passage)]
    return {"number": wanted.text, "total": len(found), "places": found[:MOST]}


def _number(text: str) -> Figure:
    """« 41,8 », « 41.8 », « 90 % » or « huit »: one number, and nothing else."""
    text = text.strip()
    read = [figure for figure in figures(text, "fr") if figure.kind == "value"]
    if len(read) != 1 or re.search(r"\w", text[: read[0].start] + text[read[0].end :]):
        raise NotOneNumberError
    return read[0]


def _is_same(wanted: Figure, read: Figure) -> bool:
    if read.kind != "value" or read.value != wanted.value:
        return False
    return not wanted.unit or read.unit in ("", wanted.unit)


def _in_passage(wanted: Figure, passage: dict) -> list[dict]:
    if passage["kind"] == "reference":
        return []
    table = passage["table"]
    return _in_text(wanted, passage) + (_in_table(wanted, passage) if table else [])


def _in_text(wanted: Figure, passage: dict) -> list[dict]:
    text, found = passage["text"], []
    for start, sentence in sentences(text):
        here = [f for f in figures(text, "en") if start <= f.start < start + len(sentence)]
        for figure in here:
            if not _is_same(wanted, figure):
                continue
            unsure = passage["problem"] or (
                "Lecture douteuse" if doubtful_at(figure, passage) else ""
            )
            found.append(
                _place(passage, sentence.strip(), figure.text, unsure, rects_of([figure], passage))
            )
    if not found and may_be_read(wanted, passage["numbers"]):
        found.append(_place(passage, "", wanted.text, "Lecture douteuse", []))
    return found


def _in_table(wanted: Figure, passage: dict) -> list[dict]:
    table, found = passage["table"], []
    for row in table["rows"]:
        for cell in row["cells"]:
            is_there = any(_is_same(wanted, f) for f in figures(cell["text"], "en"))
            if not is_there and not may_be_read(wanted, cell["numbers"]):
                continue
            unsure = passage["problem"] or table["problem"] or row["problem"] or cell["problem"]
            if cell["doubtful"] or not is_there:
                unsure = unsure or "Lecture douteuse"
            if cell["column"] < 0:
                unsure = unsure or "Colonne incertaine"
            place = None
            if not unsure:
                header = table["columns"][cell["column"]]
                place = ", ".join(filter(None, [row["label"], header["group"], header["name"]]))
            found.append(_place(passage, "", cell["text"], unsure, [cell["rect"]], place))
    if not found and any(
        _is_same(wanted, f)
        for line in table.get("words", "").split("\n")
        for f in figures(line, "en")
    ):
        found.append(_place(passage, "", wanted.text, table["problem"] or "Case incertaine", []))
    return found


def _place(
    passage: dict,
    sentence: str,
    value: str,
    unsure: str,
    rects: list,
    place: str | None = None,
) -> dict:
    """A doubtful place opens the page, and nothing is framed on it."""
    return {
        "passage": passage,
        "sentence": sentence,
        "value": value,
        "place": place,
        "problem": unsure,
        "rects": [] if unsure else rects,
    }
