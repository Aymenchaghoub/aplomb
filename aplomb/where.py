"""« Où est ce chiffre ? »: every place where the article prints a number.

No model is needed. A doubtful reading is listed as doubtful: it is never shown as found.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, replace
from decimal import Decimal

from aplomb.control import doubtful_at, is_one_value, may_be_read, rects_of, sentences
from aplomb.errors import AplombError
from aplomb.figures import Figure, figures

MOST = 60


class NotOneNumberError(AplombError):
    status = 422

    def __init__(self) -> None:
        super().__init__("not_one_number", "Écris un seul nombre, par exemple 41,8 ou 90 %.")


# « 4,000 » is 4 in French, and 4000 when it is copied from the article. « 0,125 » is clear.
_TWO_READINGS = re.compile(r"([1-9]\d{0,2})[.,](\d{3})(?!\d)")


@dataclass(frozen=True)
class _Wanted:
    text: str
    unit: str
    readings: tuple[Figure, ...]
    digits: str = ""  # when the number has two readings, only the same digits are the same number

    def is_in(self, read: Figure) -> bool:
        if read.kind != "value" or read.value not in [one.value for one in self.readings]:
            return False
        return not self.digits or re.sub(r"\D", "", read.text) == self.digits

    def may_begin(self, read: Figure) -> bool:
        digits = re.sub(r"\D", "", read.text)
        return any(digits.startswith(re.sub(r"\D", "", one.text)) for one in self.readings)

    def may_be(self, numbers: list[dict]) -> bool:
        return any(may_be_read(one, numbers) for one in self.readings)


def places(text: str, passages: list[dict]) -> dict:
    """The places in reading order. ``total`` also counts the ones left out of the list."""
    wanted = _number(text)
    found = [place for passage in passages for place in _in_passage(wanted, passage)]
    return {"number": wanted.text, "total": len(found), "places": found[:MOST]}


def _number(text: str) -> _Wanted:
    """« 41,8 », « 41.8 », « 90 % » or « huit »: one number, and nothing else."""
    text = re.sub(r"^\s*([-−–])\s+(?=\d)", r"\1", text).strip()
    read = [figure for figure in figures(text, "fr") if figure.kind == "value"]
    if len(read) != 1 or re.search(
        r"[^\s.,;:!?«»\"'()]", text[: read[0].start] + text[read[0].end :]
    ):
        raise NotOneNumberError
    (one,) = read
    if match := _TWO_READINGS.match(text):
        thousands = replace(one, value=Decimal(match[1] + match[2]))
        return _Wanted(one.text, one.unit, (one, thousands), match[1] + match[2])
    return _Wanted(one.text, one.unit, (one,))


def _in_passage(wanted: _Wanted, passage: dict) -> list[dict]:
    if passage["kind"] == "reference":
        return []
    table = passage["table"]
    return _in_text(wanted, passage) + (_in_table(wanted, passage) if table else [])


def _in_text(wanted: _Wanted, passage: dict) -> list[dict]:
    text, found, seen = passage["text"], [], []
    for start, sentence in sentences(text):
        here = [f for f in figures(text, "en") if start <= f.start < start + len(sentence)]
        for figure in here:
            if not wanted.is_in(figure) or wanted.unit not in ("", figure.unit):
                continue
            seen.append(figure)
            unsure = passage["problem"] or (
                "Lecture douteuse" if doubtful_at(figure, passage) else ""
            )
            found.append(
                _place(passage, sentence.strip(), figure.text, unsure, rects_of([figure], passage))
            )
    # The same number may also be hidden behind a mark elsewhere in the passage.
    for number in passage["numbers"]:
        is_listed = any(f.start < number["end"] and number["start"] < f.end for f in seen)
        if not is_listed and wanted.may_be([number]):
            found.append(_place(passage, "", wanted.text, "Lecture douteuse", []))
    return found


def _in_table(wanted: _Wanted, passage: dict) -> list[dict]:
    table, found = passage["table"], []
    for label, is_doubtful in _labels(table).items():
        read = figures(label, "en")
        is_there = any(wanted.is_in(f) and wanted.unit in ("", f.unit) for f in read)
        # The mark is glued to the end: « Beam 41 » may be « Beam 4 ».
        if is_there or is_doubtful and any(wanted.may_begin(f) for f in read):
            unsure = "Lecture douteuse" if is_doubtful else ""
            found.append(_place(passage, "", label, passage["problem"] or unsure, []))
    for row in table["rows"]:
        for cell in row["cells"]:
            read = figures(cell["text"], "en")
            # The unit of a cell is often in its header, which is shown beside it.
            is_there = any(wanted.is_in(f) and f.unit in ("", wanted.unit or f.unit) for f in read)
            if not is_there and not wanted.may_be(cell["numbers"]):
                continue
            unsure = passage["problem"] or table["problem"] or row["problem"] or cell["problem"]
            if cell["doubtful"] or not is_there:
                unsure = unsure or "Lecture douteuse"
            if cell["column"] < 0:
                unsure = unsure or "Colonne incertaine"
            if not unsure and not is_one_value(cell["text"], read[0]):
                unsure = "La case contient plus qu’une valeur"
            rects = [] if cell["touches_rule"] else [cell["rect"]]
            place = None
            if not unsure:
                header = table["columns"][cell["column"]]
                place = ", ".join(filter(None, [row["label"], header["group"], header["name"]]))
            found.append(_place(passage, "", cell["text"], unsure, rects, place))
    if not found and any(
        wanted.is_in(f) for line in table.get("words", "").split("\n") for f in figures(line, "en")
    ):
        found.append(_place(passage, "", wanted.text, table["problem"] or "Case incertaine", []))
    return found


def _labels(table: dict) -> dict[str, bool]:
    """Each title once, and whether a small unexplained character is glued to it."""
    found = {row["label"]: bool(row["problem"]) for row in table["rows"] if row["label"]}
    for index, column in enumerate(table["columns"]):
        cells = [c for row in table["rows"] for c in row["cells"] if c["column"] == index]
        # The reading of the PDF gives this problem to every cell of the column.
        is_doubtful = bool(cells) and all(cell["problem"] for cell in cells)
        for name in filter(None, (column["group"], column["name"])):
            found[name] = found.get(name, False) or is_doubtful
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
