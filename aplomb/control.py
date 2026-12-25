"""Check a written answer against the passages it was written from (ADR 0004).

The code decides, never the model. A claim whose check fails is withdrawn. A figure that cannot be
checked is never shown. No check here establishes that a passage supports its claim.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal

from aplomb.figures import UNITS, Figure, figures, names, squash

LONGEST = 400
NOT_IN_TABLE = "Un chiffre n’a pas pu être contrôlé : lis-le directement dans le tableau."
NOT_IN_PASSAGE = "Un chiffre n’a pas pu être contrôlé : lis-le directement dans le passage."

# How a French sentence names what a table abbreviates.
_ALIASES = {
    "ende": ("anglaisallemand", "anglaisversallemand", "anglaisverslallemand", "enversde"),
    "enfr": ("anglaisfrancais", "anglaisversfrancais", "anglaisverslefrancais", "enversfr"),
    "deen": ("allemandanglais", "allemandversanglais", "allemandverslanglais"),
    "fren": ("francaisanglais", "francaisversanglais", "francaisverslanglais"),
}


class Withdrawn(Exception):  # noqa: N818 - the normal end of a failed check
    """The claim is not shown. The reason is kept in the traces only."""


class Uncheckable(Exception):  # noqa: N818
    """The figure is in the passage, but nothing says it was read or placed correctly."""


@dataclass
class Claim:
    """One sentence as the model wrote it, with the place it says it comes from."""

    sentence: str
    passage: int  # rank in the passages that were given, from 1
    row: str = ""
    column: str = ""
    group: str = ""
    value: str = ""
    unit: str = ""


@dataclass
class Checked:
    status: str  # table, text, to_check, two_values, uncheckable or withdrawn
    passage: int
    sentence: str = ""  # empty when nothing may be shown
    message: str = ""
    reason: str = ""  # for the traces, never shown
    provenance: dict = field(default_factory=dict)
    figures: list[dict] = field(default_factory=list)  # place of each figure in the sentence
    rects: list[list[float]] = field(default_factory=list)  # place of the figures on the page
    place_is_sure: bool = True
    other: dict | None = None  # the other value given by the article


def check(claim: Claim, passages: list[dict], question: str = "") -> Checked:
    """The status of one claim. Nothing false or doubtful is left in what is returned to show."""
    if not 1 <= claim.passage <= len(passages):
        return Checked("withdrawn", 0, reason="Le passage cité n’existe pas")
    passage = passages[claim.passage - 1]
    try:
        sentence = _clean(claim.sentence)
        return _check(claim, sentence, passage, question)
    except Withdrawn as error:
        return Checked("withdrawn", claim.passage, reason=str(error))
    except Uncheckable as error:
        message = NOT_IN_TABLE if passage["table"] else NOT_IN_PASSAGE
        return Checked("uncheckable", claim.passage, message=message, reason=str(error))


def _clean(sentence: str) -> str:
    sentence = " ".join(sentence.split())
    # Some models repeat the number of the passage in the sentence.
    sentence = re.sub(
        r"\s*(?:\[\d+\]|\((?:passage|cf\. passage)\s*\d+\))", "", sentence, flags=re.I
    )
    if not sentence or len(sentence) > LONGEST:
        raise Withdrawn("La phrase est vide ou trop longue")
    if re.search(r"https?:|www\.|</?\w+|\]\(|\*\*|`", sentence):
        raise Withdrawn("La phrase contient un lien ou de la mise en forme")
    return sentence


def _check(claim: Claim, sentence: str, passage: dict, question: str) -> Checked:
    found = figures(sentence, "fr")
    _check_names(sentence, passage, question)
    values = [figure for figure in found if figure.kind == "value"]
    _check_places([figure for figure in found if figure.kind != "value"], passage)
    provenance = {"section": passage["section"], "page": passage["page"]}
    if not values:
        return Checked(
            "to_check",
            claim.passage,
            sentence,
            provenance=provenance,
            place_is_sure=not passage["problem"],
        )
    table = passage["table"]
    if table and _is_from_table(claim, values, passage):
        result = _check_table(claim, sentence, values, passage)
    else:
        result = _check_text(claim, sentence, values, passage)
    result.provenance = {**result.provenance, **provenance}
    result.figures = [{"start": f.start, "end": f.end} for f in values]
    return result


def _check_names(sentence: str, passage: dict, question: str) -> None:
    """« GPT-4 » or « NF4 »: a name with a digit must be written somewhere, letter for letter."""
    known = squash(" ".join([question, passage["section"] or "", *_all_texts(passage)]))
    for name in names(sentence):
        if squash(name) not in known:
            raise Withdrawn(f"« {name} » n’est pas dans le passage")


def _all_texts(passage: dict) -> list[str]:
    texts = [passage["text"]]
    if table := passage["table"]:
        texts += [table["stub"], table.get("words", "")]
        texts += [f"{column['group'] or ''} {column['name']}" for column in table["columns"]]
        for row in table["rows"]:
            texts += [row["label"], *(cell["text"] for cell in row["cells"])]
    return texts


def _check_places(places: list[Figure], passage: dict) -> None:
    """« Tableau 2 », « section 6.1 » or « [28] » must be the ones of the passage."""
    source = f"Section {passage['section'] or ''}. {passage['text']}"
    known = {figure.key for figure in figures(source, "en")}
    for place in places:
        if place.key not in known:
            raise Withdrawn(f"« {place.text} » n’est pas un repère du passage")


# Text


def _check_text(claim: Claim, sentence: str, values: list[Figure], passage: dict) -> Checked:
    known = [f for f in figures(passage["text"], "en") if f.kind == "value"]
    rects: list = []
    forgotten = []
    uncheckable = ""
    is_found = False
    for figure in values:
        same = [k for k in known if k.value == figure.value and _same_bound(figure, k)]
        same = [k for k in same if not figure.unit or k.unit == figure.unit]
        clear = [k for k in same if not _doubtful_at(k, passage)]
        if clear:
            is_found = True
            rects += _rects_of(clear, passage)
            if not figure.unit and clear[0].unit:
                forgotten.append(clear[0].unit)
        elif figure.value == 1 and not figure.unit and re.search(r"\bone\b", passage["text"], re.I):
            continue  # « 1 couche » for « one layer »: an article, not a figure
        elif same or _may_be_read(figure, passage["numbers"]):
            uncheckable = f"La lecture de « {figure.text} » est douteuse"
        else:
            raise Withdrawn(f"« {figure.text} » n’est pas dans le passage")
    if uncheckable:
        raise Uncheckable(uncheckable)
    if not is_found:
        return Checked("to_check", claim.passage, sentence, place_is_sure=not passage["problem"])
    provenance = {"unit": forgotten[0], "unit_from": "passage"} if forgotten else {}
    sure = not passage["problem"] and bool(rects)
    return Checked(
        "text", claim.passage, sentence, provenance=provenance, rects=rects, place_is_sure=sure
    )


def _same_bound(written: Figure, read: Figure) -> bool:
    """« Moins de 10 » is not « 10 ». « Environ » changes no value: it is not compared."""
    strict = {"<", ">"}
    return (written.bound if written.bound in strict else "") == (
        read.bound if read.bound in strict else ""
    )


def _overlapping(figure: Figure, passage: dict) -> list[dict]:
    return [n for n in passage["numbers"] if n["start"] < figure.end and figure.start < n["end"]]


def _doubtful_at(figure: Figure, passage: dict) -> bool:
    return any(number["doubtful"] for number in _overlapping(figure, passage))


def _rects_of(found: list[Figure], passage: dict) -> list:
    """The place of the figure, only when it is printed once: otherwise the choice is not ours."""
    if len(found) != 1:
        return []
    return [rect for number in _overlapping(found[0], passage) for rect in number["rects"]]


def _may_be_read(figure: Figure, numbers: list[dict]) -> bool:
    readings = [r for n in numbers if n["doubtful"] for r in n["readings"]]
    return any(figure.value == read.value for r in readings for read in figures(r, "en"))


# Tables


def _is_from_table(claim: Claim, values: list[Figure], passage: dict) -> bool:
    """A figure printed in a table always goes through the check of tables."""
    if claim.row or claim.column:
        return True
    return any(_is_in_table(figure, passage["table"]) for figure in values)


def _is_in_table(figure: Figure, table: dict) -> bool:
    texts = [cell["text"] for row in table["rows"] for cell in row["cells"]]
    texts += table.get("words", "").split("\n")
    if any(f.value == figure.value for text in texts for f in figures(text, "en")):
        return True
    numbers = [n for row in table["rows"] for cell in row["cells"] for n in cell["numbers"]]
    return _may_be_read(figure, numbers)


def _check_table(claim: Claim, sentence: str, values: list[Figure], passage: dict) -> Checked:
    table = passage["table"]
    main = _written_value(claim, values, table)
    if table["problem"]:
        raise Uncheckable(table["problem"])
    column = _column(claim, table)
    row = _row(claim, table)
    cell = next((c for c in row["cells"] if c["column"] == column), None)
    if cell is None:
        raise Withdrawn("La case annoncée est vide")
    _names_no_other(sentence, claim, row, column, table)
    if row["problem"] or cell["problem"]:
        raise Uncheckable(row["problem"] or cell["problem"])
    read = figures(cell["text"], "en")
    if cell["doubtful"]:
        if _may_be_read(main, cell["numbers"]) or main.value in [f.value for f in read]:
            raise Uncheckable("La lecture de la case est douteuse")
        raise Withdrawn(f"« {main.text} » n’est aucune lecture de la case")
    if not read or read[0].value != main.value or not _same_bound(main, read[0]):
        raise Withdrawn(f"La case annoncée contient « {cell['text']} », pas « {main.text} »")
    unit, unit_from = _unit(read[0], table["columns"][column], passage["text"])
    announced = main.unit or UNITS.get(claim.unit.strip().lower(), "")
    if announced and announced != unit:
        raise Withdrawn(f"L’unité « {announced} » n’est pas celle du tableau")
    _check_others([f for f in values if f is not main], read, row, table, column, passage)
    names_of_cell = table["columns"][column]
    provenance = {
        "row": row["label"],
        "column": names_of_cell["name"],
        "group": names_of_cell["group"],
        "table": _label(passage["text"]),
        "value": cell["text"],
        "unit": unit or None,
        "unit_from": unit_from,
        "unit_is_missing": not unit,
    }
    return Checked(
        "table",
        claim.passage,
        sentence,
        provenance=provenance,
        rects=[cell["rect"]],
        place_is_sure=not (passage["problem"] or cell["touches_rule"]),
    )


def _written_value(claim: Claim, values: list[Figure], table: dict) -> Figure:
    """The figure of the sentence that is said to be in the table. It has to be there."""
    announced = [f.value for f in figures(claim.value, "fr") + figures(claim.value, "en")]
    main = next((f for f in values if f.value in announced), None)
    if claim.value and main is None:
        raise Withdrawn("La valeur annoncée n’est pas celle de la phrase")
    main = main or next((f for f in values if _is_in_table(f, table)), None)
    if main is None or not _is_in_table(main, table):
        raise Withdrawn("La valeur n’est pas dans le tableau")
    return main


def _plain(label: str) -> str:
    """A label without its citation: « ByteNet [18] » is named « ByteNet »."""
    return squash(re.sub(r"\[[\d,\s]+\]", "", label))


def _row(claim: Claim, table: dict) -> dict:
    wanted = _plain(claim.row)
    rows = [row for row in table["rows"] if wanted and _plain(row["label"]) == wanted]
    if not rows:
        raise Withdrawn(f"La ligne « {claim.row} » n’est pas dans le tableau")
    if len(rows) > 1:
        raise Uncheckable("Deux lignes portent le même intitulé")
    return rows[0]


def _column(claim: Claim, table: dict) -> int:
    """The announced column. Its group is needed when two columns share a name."""
    group, name = _plain(claim.group), _plain(claim.column)
    found = []
    for index, column in enumerate(table["columns"]):
        own_group, own = _plain(column["group"] or ""), _plain(column["name"])
        full = {own_group + own, own + own_group}
        if group:
            is_named = group + name in full
        else:
            is_named = name in {own, *full}
        if name and is_named:
            found.append(index)
    if len(found) != 1:
        raise Withdrawn(f"La colonne « {claim.group} {claim.column} » n’est pas établie")
    return found[0]


def _names_no_other(sentence: str, claim: Claim, row: dict, column: int, table: dict) -> None:
    """The sentence may not give the figure of a row, or of a column, to another one."""
    text = sentence.lower()
    own = _plain(row["label"])
    others = {_plain(other["label"]): other["label"] for other in table["rows"]}
    for plain, label in others.items():
        if plain != own and plain not in own and _is_said(plain, text, own):
            raise Withdrawn(f"La phrase nomme une autre ligne : « {label} »")
    mine = table["columns"][column]
    own_names = {_plain(mine["name"]), _plain(mine["group"] or "")}
    for other in table["columns"]:
        for name in (other["name"], other["group"] or ""):
            plain = _plain(name)
            if plain not in own_names and _is_said(plain, text, "".join(own_names)):
                raise Withdrawn(f"La phrase nomme une autre colonne : « {name} »")


def _is_said(plain: str, sentence: str, own: str) -> bool:
    """Whether the sentence names it, by its own words or by the usual French ones."""
    if len(plain) < 3 and not plain.isdigit():
        return False
    words = [squash(word) for word in re.findall(r"[\w+]+(?:[-.][\w+]+)*", sentence)]
    joined = {
        "".join(words[start:end])
        for start in range(len(words))
        for end in range(start + 1, min(len(words), start + 8) + 1)
    }
    if any(alias in joined for alias in _ALIASES.get(plain, ())):
        return True
    return plain in joined and not plain.isdigit()


def _unit(read: Figure, column: dict, caption: str) -> tuple[str, str | None]:
    """The unit of a cell, looked for in the cell, then in its header, then in the caption."""
    if read.unit:
        return read.unit, "cell"
    if unit := _only_unit(f"{column['name']} {column['group'] or ''}"):
        return unit, "header"
    if unit := _only_unit(caption):
        return unit, "caption"
    return "", None


def _only_unit(text: str) -> str:
    """A unit written alone, such as « (in percent) » or « (FLOPs) ». Two units settle nothing."""
    found = set()
    for part in re.findall(r"\(([^()]*)\)|\bin ([\w%]+)|\b(percentage)\b", text, re.I):
        words = " ".join(part).lower().strip().removeprefix("in ").strip()
        if words == "percentage" or words in UNITS:
            found.add("%" if words == "percentage" else UNITS[words])
    if text.strip().endswith("%"):
        found.add("%")
    return found.pop() if len(found) == 1 else ""


def _label(caption: str) -> str | None:
    match = re.match(r"Table\s+([\w.]*\w)", caption, re.I)
    return f"Tableau {match[1]}" if match else None


def _check_others(
    others: list[Figure], read: list[Figure], row: dict, table: dict, column: int, passage: dict
) -> None:
    """Any other figure of the sentence is a condition: it must be a label or in the caption."""
    header = table["columns"][column]
    known: list[tuple[Decimal, str]] = [(f.value, f.unit) for f in read[1:]]
    for text in (passage["text"], row["label"], header["name"], header["group"] or ""):
        known += [(f.value, f.unit) for f in figures(text, "en") if f.kind == "value"]
    for figure in others:
        if not any(
            value == figure.value and (not figure.unit or figure.unit == unit)
            for value, unit in known
        ):
            raise Withdrawn(f"« {figure.text} » n’est ni dans la case, ni dans la légende")
