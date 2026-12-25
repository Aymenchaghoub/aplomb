"""Check a written answer against the passages it was written from (ADR 0004).

The code decides, never the model. A claim whose check fails is withdrawn. A figure that cannot be
checked is never shown. No check here establishes that a passage supports its claim.
"""

from __future__ import annotations

import re
from dataclasses import dataclass, field
from decimal import Decimal

from aplomb import wording
from aplomb.figures import (
    FRENCH_NUMBERS,
    Figure,
    figures,
    names,
    squash,
    unit_named,
    unread,
    word_key,
    words_with_digits,
)

LONGEST = 400
NOT_IN_TABLE = "Un chiffre n’a pas pu être contrôlé : lis-le directement dans le tableau."
NOT_IN_PASSAGE = "Un chiffre n’a pas pu être contrôlé : lis-le directement dans le passage."

# Enough to tell a French sentence from an extract copied in English.
_ENGLISH = frozenset(
    "the of is are was were to and with we by from this that it its our as".split()
)
_FRENCH = frozenset(
    "le la les l un une des du de d et est sont a ont avec pour par que qui en au aux dans sur "
    "ce cette ces il elle ils elles nous on se son sa ses".split()
)

# How a French sentence names what a table abbreviates.
_ALIASES = {
    "ende": (
        "anglaisallemand",
        "anglaisversallemand",
        "anglaisverslallemand",
        "enversde",
        "englishtogerman",
        "englishgerman",
    ),
    "enfr": (
        "anglaisfrancais",
        "anglaisversfrancais",
        "anglaisverslefrancais",
        "enversfr",
        "englishtofrench",
        "englishfrench",
    ),
    "deen": (
        "allemandanglais",
        "allemandversanglais",
        "allemandverslanglais",
        "germantoenglish",
        "germanenglish",
    ),
    "fren": (
        "francaisanglais",
        "francaisversanglais",
        "francaisverslanglais",
        "frenchtoenglish",
        "frenchenglish",
    ),
}


_LANGUAGES = {
    "en": "anglais|english",
    "de": "allemand|german",
    "fr": "fran[çc]ais|french",
    "ro": "roumain|romanian",
    "es": "espagnol|spanish",
    "it": "italien|italian",
    "pt": "portugais|portuguese",
    "nl": "néerlandais|dutch",
    "cs": "tchèque|czech",
    "fi": "finnois|finnish",
    "ru": "russe|russian",
    "zh": "chinois|chinese",
    "ja": "japonais|japanese",
}

# What a French sentence calls the measure of a column.
_MEASURED = {
    r"coût\w*": {"cost", "costs"},
    r"mémoire": {"memory"},
    r"exactitude": {"accuracy"},
    r"précision": {"precision", "accuracy"},
    r"rappel": {"recall"},
    r"paramètres?": {"parameters", "params"},
    r"dur(?:e|ent|ée|ées)|temps": {"time", "duration"},
    r"vitesse": {"speed"},
    r"erreurs?": {"error", "errors"},
    r"perplexité": {"perplexity"},
    r"taille|pèsent?": {"size"},
    r"pertes?": {"loss"},
}

_MEASURES = ("bleu", "accuracy", "f1", "perplexity", "rouge", "error rate", "elo", "wer", "score")

# An address, a link or a tag, however it is written: the sentence is shown to the reader.
ADDRESS = re.compile(
    r"\w+://|\b(?:https?|mailto|javascript):|\bwww\.|\S@[\w-]+\.[a-z]|(?<!\S)@\w|</?\w+|\]\("
    r"|\b[\w-]+\.(?:org|com|net|edu|gov|info|io|ai|app|dev|eu|fr|co|ly|me|xyz)\b"
    r"|(?-i:\b[\w-]{2,}\.[a-z]{2,}\b)",
    re.I,
)

# A sign that changes a value, or that no rule reads. « → » and « -> » only link two languages.
_SIGNS = re.compile(
    r"(?:^|[^\d\s)]\s)[-–]\s+\d|(?<!-)[<>≤≥≈~](?!\s*\d)|[≠±‰‱⇒←↔⇐⇔÷∓]|√\s*\d|—\s*\d|\w—\w"
    r"|\(\s*[-–−—]\s*\w|(?<!\d)\s[-–−—]\s+(?:" + "|".join(FRENCH_NUMBERS) + r")\b"
    r"|(?<!au )(?<!ou )(?<!du )\bmoins\s+(?:" + "|".join(FRENCH_NUMBERS) + r")\b",
    re.I,
)

# The words that tell two rows of a table apart, as a French sentence says them.
_QUALIFIERS = {
    "big": {"grand", "grande", "gros", "grosse"},
    "large": {"grand", "grande", "gros", "grosse"},
    "small": {"petit", "petite"},
    "single": {"seul", "seule", "unique"},
    "ensemble": {"ensembles"},
    "with": {"avec"},
    "without": {"sans"},
    "no": {"sans"},
    "average": {"moyenne"},
    "random": {"aléatoire", "aléatoires", "aléatoirement"},
}


# In the label of a row that has nothing else in common, these words name no model.
_ORDINARY = set(_QUALIFIERS) - {"big", "large", "small"} | {"model", "our", "and", "the", "of"}


# « 4,000 » is 4 for a French reader and 4000 for the article.
_TWO_READINGS = re.compile(r"[1-9]\d{0,2}[.,]\d{3}")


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


def check(
    claim: Claim, passages: list[dict], question: str = "", article: list[dict] | None = None
) -> Checked:
    """The status of one claim. Nothing false or doubtful is left in what is returned to show."""
    if not 1 <= claim.passage <= len(passages):
        return Checked("withdrawn", 0, reason="Le passage cité n’existe pas")
    passage = passages[claim.passage - 1]
    try:
        sentence = _clean(claim.sentence)
        return _check(claim, sentence, passage, question, article or [])
    except Withdrawn as error:
        return Checked("withdrawn", claim.passage, reason=str(error))
    except Uncheckable as error:
        message = NOT_IN_TABLE if passage["table"] else NOT_IN_PASSAGE
        return Checked("uncheckable", claim.passage, message=message, reason=str(error))


def _clean(sentence: str) -> str:
    sentence = re.sub("[\u2010-\u2012\u2015\ufe63\uff0d]", "-", sentence)  # every other dash
    sentence = re.sub(
        r"\*+(?=\S)|(?<=\S)\*+|__|`", "", " ".join(sentence.split())
    )  # bold, never shown
    # Some models repeat the number of the passage in the sentence.
    sentence = re.sub(
        r"\s*(?:\[\d+\]|\((?:passage|cf\. passage)\s*\d+\))", "", sentence, flags=re.I
    )
    if not sentence or len(sentence) > LONGEST:
        raise Withdrawn("La phrase est vide ou trop longue")
    if ADDRESS.search(sentence):
        raise Withdrawn("La phrase contient un lien ou de la mise en forme")
    if _SIGNS.search(sentence):
        raise Withdrawn("Un signe de la phrase peut changer la valeur")
    if len(sentence.split()) < 3:
        raise Withdrawn("Ce n’est pas une phrase")
    if re.search(r"\b(?:passages?|la question|abstention)\b", sentence, re.I):
        raise Withdrawn("La phrase parle de la question ou des passages, pas de l’article")
    words = re.findall(r"[a-zà-ÿ]+", sentence.lower())
    if sum(word in _ENGLISH for word in words) > sum(word in _FRENCH for word in words):
        raise Withdrawn("La phrase est en anglais : c’est une copie, pas une explication")
    return sentence


def _check(
    claim: Claim, sentence: str, passage: dict, question: str, article: list[dict]
) -> Checked:
    found = figures(sentence, "fr")
    _check_names(sentence, passage, question)
    _check_unread(unread(sentence, found), sentence, passage)
    if word := wording.absent_quantity(sentence, _all_texts(passage)):
        raise Withdrawn(f"« {word} » n’est pas dans le passage")
    values = [figure for figure in found if figure.kind == "value"]
    if part := wording.absent_relation(sentence, values, "\n".join(_all_texts(passage))):
        raise Withdrawn(f"« {part} » n’est pas dans le passage")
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
    for figure in values:
        if word := wording.unknown_unit(sentence, figure, _all_texts(passage)):
            raise Withdrawn(f"« {word} » est une unité que le passage ne donne pas")
    table = passage["table"]
    if table and _is_from_table(claim, values, passage):
        result = _check_table(claim, sentence, values, passage)
    else:
        result = _check_text(claim, sentence, values, passage, question, article)
    if result.status == "table":
        del provenance["section"]  # a table is printed where there is room for it
    result.provenance = {**result.provenance, **provenance}
    if result.status != "table":
        result.figures = [{"start": f.start, "end": f.end} for f in values]
    return result


def _check_names(sentence: str, passage: dict, question: str) -> None:
    """« GPT-4 » or « NF4 »: a name with a digit must be written somewhere, letter for letter."""
    known = wording.written_names([question, passage["section"] or "", *_all_texts(passage)])
    for name in names(sentence):
        if squash(name) not in known:
            raise Withdrawn(f"« {name} » n’est pas dans le passage")


def _check_unread(words: list[str], sentence: str, passage: dict) -> None:
    """« 4h30 » is not read as a figure: it is refused, unless the passage has the same word."""
    known = {word for text in _all_texts(passage) for word in words_with_digits(text)}
    for word in words:
        if word_key(word) in known:
            continue
        rank = re.fullmatch(r"(\d+)(?:er|re|ère|e|ème|nd|nde)", word)
        after = sentence[sentence.index(word) + len(word) :] if word in sentence else ""
        if rank and wording.ranked(int(rank[1]), passage["text"], after):
            continue
        raise Withdrawn(f"« {word} » n’est pas dans le passage")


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


def _check_text(
    claim: Claim,
    sentence: str,
    values: list[Figure],
    passage: dict,
    question: str,
    article: list[dict],
) -> Checked:
    text = passage["text"]
    known = [f for f in figures(text, "en") if f.kind == "value"]
    is_negative = wording.is_negative(sentence)
    if is_negative and not wording.has_negation(text):
        raise Withdrawn("La phrase nie ce que le passage affirme")
    known_names = [question, passage["section"] or "", text]
    if re.search(r"\b(?:our|we)\b", text, re.I):
        known_names += wording.own_names(article)
    if name := wording.absent_name(sentence, known_names):
        raise Withdrawn(f"« {name} » n’est pas dans le passage")
    rects: list = []
    forgotten = []
    uncheckable = ""
    is_found = False
    for figure in values:
        same = [k for k in known if k.value == figure.value and _same_bound(figure, k)]
        same = [k for k in same if not figure.unit or k.unit == figure.unit]
        if same and _TWO_READINGS.fullmatch(figure.text):
            digits = re.sub(r"\D", "", figure.text)
            same = [k for k in same if re.sub(r"\D", "", k.text) == digits]
            if not same:
                raise Withdrawn(f"« {figure.text} » se lit de deux façons")
        if same and wording.denies(sentence, figure):
            if not any(wording.is_denied(text, k) for k in same):
                raise Withdrawn(f"La phrase nie « {figure.text} », pas le passage")
        elif same:
            same = [k for k in same if not wording.is_denied(text, k)]
            if not same:
                raise Withdrawn(f"Le passage nie « {figure.text} », pas la phrase")
        told = " ".join(_sentence_of(text, k) for k in same) or text
        if wording.is_change(sentence, figure) and not wording.has_change(told):
            raise Withdrawn(f"« {figure.text} » n’est pas une différence dans le passage")
        noun = _noun_after(sentence, figure)
        if same and noun:
            place = _counted(text, same) if passage["table"] else _label_words(text)
            if not noun & place:
                raise Withdrawn(f"« {figure.text} » compte autre chose dans le passage")
        if same and not any(_is_told_of(sentence, text, k) for k in same):
            raise Withdrawn(f"« {figure.text} » est donné pour un autre modèle ou d’autres langues")
        is_in_points = re.match(r"\s*points?\b", sentence[figure.end :])
        if same and is_in_points and all(k.unit == "%" for k in same) and "point" not in text:
            raise Withdrawn(f"« {figure.text} » est un pourcentage, pas des points")
        clear = [k for k in same if not doubtful_at(k, passage)]
        if clear:
            is_found = True
            rects += rects_of(clear, passage)
            if not figure.unit and clear[0].unit:
                forgotten.append(clear[0].unit)
        elif figure.value == 1 and not figure.unit and re.search(r"\bone\b", text, re.I):
            continue  # « 1 couche » for « one layer »: an article, not a figure
        elif same or may_be_read(figure, passage["numbers"]):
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


def doubtful_at(figure: Figure, passage: dict) -> bool:
    return any(number["doubtful"] for number in _overlapping(figure, passage))


def rects_of(found: list[Figure], passage: dict) -> list:
    """The place of the figure, only when it is printed once: otherwise the choice is not ours."""
    if len(found) != 1:
        return []
    return [rect for number in _overlapping(found[0], passage) for rect in number["rects"]]


def may_be_read(figure: Figure, numbers: list[dict]) -> bool:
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
    return may_be_read(figure, numbers)


def _check_table(claim: Claim, sentence: str, values: list[Figure], passage: dict) -> Checked:
    table = passage["table"]
    main = _written_value(claim, values, table)
    if table["problem"]:
        raise Uncheckable(table["problem"])
    row = _row(claim, table) if claim.row.strip() else _only_row(main, sentence, table)
    column = (
        _column(claim, table) if claim.column.strip() else _only_column(main, claim, row, table)
    )
    cell = next((c for c in row["cells"] if c["column"] == column), None)
    if cell is None:
        raise Withdrawn("La case annoncée est vide")
    _names_no_other(sentence, claim, row, column, table)
    _check_words(sentence, main, table["columns"][column], passage)
    if row["problem"] or cell["problem"]:
        raise Uncheckable(row["problem"] or cell["problem"])
    read = figures(cell["text"], "en")
    if cell["doubtful"]:
        if may_be_read(main, cell["numbers"]) or main.value in [f.value for f in read]:
            raise Uncheckable("La lecture de la case est douteuse")
        raise Withdrawn(f"« {main.text} » n’est aucune lecture de la case")
    if read and not is_one_value(cell["text"], read[0]):
        raise Uncheckable("La case contient plus qu’une valeur")
    if not read or read[0].value != main.value or not _same_bound(main, read[0]):
        raise Withdrawn(f"La case annoncée contient « {cell['text']} », pas « {main.text} »")
    unit, unit_from = _unit(read[0], table["columns"][column], table, passage["text"])
    announced = main.unit or unit_named(claim.unit)
    if announced and announced != unit:
        raise Withdrawn(f"L’unité « {announced} » n’est pas celle du tableau")
    others = [f for f in values if f is not main]
    _check_others(sentence, others, read, row, table, column, passage)
    _check_noun(sentence, main, table["columns"][column], unit, passage["text"])
    texts = [text for text in _all_texts(passage) if text]
    if word := wording.stranger(sentence, values, texts, _MEASURED):
        raise Withdrawn(f"« {word} » peut changer le sens de la valeur")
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
    line, value_at = _line(provenance)
    return Checked(
        "table",
        claim.passage,
        line,
        provenance=provenance,
        figures=[{"start": value_at + read[0].start, "end": value_at + read[0].end}],
        rects=[cell["rect"]],
        place_is_sure=not (passage["problem"] or cell["touches_rule"]),
    )


def _line(place: dict) -> tuple[str, int]:
    """What the reader sees of a table: the cell, copied by the code. The model wrote none of it."""
    column = ", ".join(filter(None, [place["group"], place["column"]]))
    start = f"{place['table'] or 'Tableau'}, ligne « {place['row']} », colonne « {column} » : "
    return start + place["value"], len(start)


def is_one_value(cell: str, read: Figure) -> bool:
    """« 8 ± 2 », « 8 (2) » and « 8† » give 8. « 8 / 10 », « 8:20 » and « - 8 » do not."""
    number = r"[+-]?\d[\d.,]*\s?%?"
    rest = rf"\s*(?:(?:±|\+/-)\s*{number}|\(\s*±?\s*{number}\s*\)|[*†‡§¶]+|\[[\d,\s]+\])*\s*"
    after = re.fullmatch(rest, cell[read.end :]) or (
        read.unit and re.fullmatch(r"[\s*†‡§).]*", cell[read.end :])
    )
    is_tight = not re.match(r"\d\+/-", cell[read.start :])  # « 8+/-2 » is read as 8 and −2
    return bool(re.fullmatch(r"[\s*†‡§~≈<>≤≥($€]*", cell[: read.start]) and after and is_tight)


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


def _only_row(main: Figure, sentence: str, table: dict) -> dict:
    """The writer forgot the row. The value settles it when one row prints it and is also named."""
    holding = [
        row
        for row in table["rows"]
        if any(f.value == main.value for cell in row["cells"] for f in figures(cell["text"], "en"))
    ]
    if len(holding) != 1:
        raise Withdrawn("La ligne n’est pas donnée")
    said, words = _label_words(sentence, is_french=True), _label_words(holding[0]["label"])
    others = [row["label"] for row in table["rows"] if row is not holding[0]]
    label = holding[0]["label"].strip()
    if len(label) == 1 and re.search(rf"(?<!\w){re.escape(label)}(?![\w’'])", sentence):
        words = said = {label}  # « le modèle A »
    if not said & words or any(
        len(said & _label_words(label)) > len(said & words) for label in others
    ):
        raise Withdrawn("La ligne n’est pas donnée, et la phrase ne la nomme pas")
    if _plain(holding[0]["label"]) in map(_plain, others):
        raise Uncheckable("Deux lignes portent le même intitulé")
    return holding[0]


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


def _only_column(main: Figure, claim: Claim, row: dict, table: dict) -> int:
    """The writer forgot the column. The row settles it when it prints the value only once."""
    group = _plain(claim.group)
    holding = [
        cell["column"]
        for cell in row["cells"]
        if any(f.value == main.value for f in figures(cell["text"], "en"))
    ]
    if len(holding) != 1 or holding[0] < 0:
        raise Withdrawn("La colonne n’est pas donnée")
    column = table["columns"][holding[0]]
    if group and group not in {_plain(column["group"] or ""), _plain(column["name"])}:
        raise Withdrawn(f"La valeur n’est pas dans le groupe « {claim.group} »")
    return holding[0]


def _names_no_other(sentence: str, claim: Claim, row: dict, column: int, table: dict) -> None:
    """The sentence may not give the figure of a row, or of a column, to another one."""
    text = sentence.lower()
    own = _plain(row["label"])
    others = {_plain(other["label"]): other["label"] for other in table["rows"]}
    for plain, label in others.items():
        if plain != own and plain not in own and _is_said(plain, text, own):
            raise Withdrawn(f"La phrase nomme une autre ligne : « {label} »")
    said, words = _label_words(sentence, is_french=True), _label_words(row["label"])
    for label in others.values():
        theirs = _label_words(label)
        if theirs == words:
            continue
        if not theirs & words:
            theirs -= _ORDINARY
        if said & (theirs - words):
            raise Withdrawn(f"La phrase emploie un mot d’une autre ligne : « {label} »")
        if theirs and theirs < words and theirs <= said and not (words - theirs) & said:
            raise Withdrawn(f"La phrase décrit plutôt une autre ligne : « {label} »")
    mine = table["columns"][column]
    own_texts = f"{row['label']} {mine['name']} {mine['group'] or ''}"
    for letter in re.findall(r"(?<![\w-])[A-Z](?![\w’'-])", sentence):
        is_said = re.search(rf"(?<!\w){letter}(?!\w)", own_texts)
        if not is_said and not (letter == "A" and sentence.startswith("A ")):
            raise Withdrawn(f"« {letter} » ne nomme pas la ligne")
    _check_languages(sentence, mine)
    _check_measure(sentence, mine, table)
    own_names = {_plain(mine["name"]), _plain(mine["group"] or "")}
    for other in table["columns"]:
        for name in (other["name"], other["group"] or ""):
            plain = _plain(name)
            if plain not in own_names and _is_said(plain, text, "".join(own_names)):
                raise Withdrawn(f"La phrase nomme une autre colonne : « {name} »")


def _check_words(sentence: str, main: Figure, column: dict, passage: dict) -> None:
    """A cell gives a value. It never says « pas », « un gain de », or the name of another model."""
    if wording.is_negative(sentence):
        raise Withdrawn("La phrase est négative : une case ne nie rien")
    header = f"{column['group'] or ''} {column['name']}"
    if wording.is_change(sentence, main) and not wording.has_change(header, is_header=True):
        raise Withdrawn("La phrase parle d’une différence, pas de la valeur de la case")
    if name := wording.absent_name(sentence, [passage["section"] or "", *_all_texts(passage)]):
        raise Withdrawn(f"« {name} » n’est pas dans le tableau")


def _pair_of(column: dict) -> list[str]:
    return _languages(column["name"]) or _languages(column["group"] or "")


def _check_languages(sentence: str, column: dict) -> None:
    """« En français » or « de l’allemand à l’anglais » must be the pair of the column."""
    pair = _pair_of(column)
    if len(pair) == 2 and not _is_pair(sentence, pair):
        raise Withdrawn("La phrase parle d’une autre paire de langues que la colonne")


def _sentence_of(text: str, figure: Figure) -> str:
    return [one for start, one in sentences(text) if start <= figure.start][-1]


def _is_told_of(sentence: str, text: str, figure: Figure) -> bool:
    """The English sentence that gives the figure must have the languages and size of the claim."""
    own = _sentence_of(text, figure)
    if wording.is_other_size(sentence, own):
        return False
    theirs = _languages(own)
    if len(theirs) == 2:
        return _is_pair(sentence, theirs)
    return not theirs or set(_languages(sentence)) <= set(theirs)


_CODES = "|".join(code.upper() for code in _LANGUAGES)


def _is_pair(sentence: str, pair: list[str]) -> bool:
    for match in re.finditer(rf"\b({_CODES})\b(\W{{1,4}})(?=({_CODES})\b)", sentence):
        if match[2].strip() not in {"", "-", "–", "/", "→", "->"}:
            return False
        if [match[1].lower(), match[3].lower()] != pair:
            return False
    said = _languages(sentence)
    if not said:
        return True
    source, target = _direction(sentence)
    if len(said) == 2 and not source and not target:
        source, target = said
    return set(said) <= set(pair) and source in {"", pair[0]} and target in {"", pair[1]}


def _direction(sentence: str) -> tuple[str, str]:
    """« En français », « vers le français », « à partir de l’anglais », « depuis l’anglais »."""
    found = {"source": "", "target": ""}
    for first, one in _LANGUAGES.items():
        for second, other in _LANGUAGES.items():
            if re.search(rf"\b(?:{one})\w*[-–/→](?:vers-)?(?:{other})", sentence, re.I):
                return first, second  # « français-français » too
    article = r"(?:de |du |le |la |l[’'])*"
    for role, before in (("source", "(?:à partir|depuis|de l[’']|du)"), ("target", "(?:vers|en)")):
        for code, words in _LANGUAGES.items():
            if re.search(rf"\b{before}\s*{article}(?:{words})(?!\w*\s?[-–/]\s?\w)", sentence, re.I):
                found[role] = code
    return found["source"], found["target"]


def _languages(text: str) -> list[str]:
    """The languages, in the order of the text. « EN-DE » gives both."""
    found = {}
    for code, words in _LANGUAGES.items():
        if match := re.search(rf"\b(?:{words})", text, re.I):
            found[code] = match.start()
    codes = "|".join(_LANGUAGES)
    link = r"\s*(?:→|->|[-–/]|\bto\b|\bvers\b)\s*"
    if match := re.search(rf"\b({codes}){link}({codes})\b", text, re.I):
        for index in (1, 2):
            found.setdefault(match[index].lower(), match.start(index))
    return sorted(found, key=found.__getitem__)


def _check_measure(sentence: str, column: dict, table: dict) -> None:
    """« Le coût » or « un gain » cannot be said of the scores when another column has it."""
    own = _header_words(column)
    said = _MARK.search(sentence)
    named = [one for one in table["columns"] if _header_words(one) & _MARKS]
    unit = _only_unit(f"{column['name']} {column['group'] or ''}")
    if said and ((named and column not in named) or unit not in {"", "%"}):
        raise Withdrawn(f"« {said[0]} » ne dit pas ce que la colonne mesure")
    others = set().union(*map(_header_words, table["columns"])) - own
    others -= wording.NEUTRAL | set(_LANGUAGES)  # « EN-DE » is not the French « de »
    others -= set().union(*(_label_words(row["label"]) for row in table["rows"]))
    for word in re.findall(r"\w+", sentence.lower()):
        meant = wording.meanings(word, _MEASURED)
        if (word in others and word not in own) or (meant & others and not meant & own):
            raise Withdrawn(f"« {word} » est la mesure d’une autre colonne")


# « Un score », « des points » or « un taux » name the marks given to a model, not its cost.
_MARK = re.compile(r"\b(?:scores?|points?|taux)\b(?! d[e’'] ?(?:apprentissage|dropout))", re.I)
_MARKS = frozenset("bleu accuracy f1 score scores rouge precision recall em exact elo wer".split())


def _check_noun(sentence: str, main: Figure, column: dict, unit: str, caption: str) -> None:
    """« 12 têtes » is not said of the layers, even if the caption speaks of heads."""
    meant = _noun_after(sentence, main)
    if not meant or meant & _header_words(column) or meant & set(_LANGUAGES):
        return
    if unit and unit.lower() in meant:
        return
    counted = _counted(caption, figures(caption, "en"))
    if not meant & (_label_words(caption) - counted):
        raise Withdrawn(f"« {main.text} » compte autre chose que ce que la phrase dit")


def _noun_after(sentence: str, figure: Figure) -> set[str]:
    """What « têtes » in « 12 têtes » may be in English. Empty for a word without a translation."""
    noun = re.match(r"\s*([^\W\d_]+)", sentence[figure.end :])
    return wording.meanings(noun[1].lower(), _MEASURED) if noun else set()


def _counted(text: str, counts: list[Figure]) -> set[str]:
    """The words beside each of these figures: « with 8 attention heads »."""
    found = set()
    for figure in counts:
        found |= set(re.findall(r"[^\W\d_]+", text[: figure.start].lower())[-2:])
        after = re.split(r"[.,;:]", text[figure.end :].lower())[0]
        found |= set(re.findall(r"[^\W\d_]+", after)[:3])
    return found


def _header_words(column: dict) -> set[str]:
    return _label_words(f"{column['name']} {column['group'] or ''}")


def _label_words(text: str, is_french: bool = False) -> set[str]:
    """The words that tell « GNMT + RL » from « GNMT + RL Ensemble »."""
    text = re.sub(r"\[[\d,\s]+\]", "", text.lower())
    if is_french:
        # « Un ensemble de données » is a set, not several models put together.
        text = re.sub(r"\bensembles? d(?:e|es|u|['’])", " ", text)
    found = {word for word in re.findall(r"\w+", text) if not word.isdigit() and len(word) > 1}
    if is_french:
        found |= {english for english, french in _QUALIFIERS.items() if found & french}
    return found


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


def _unit(read: Figure, column: dict, table: dict, caption: str) -> tuple[str, str | None]:
    """The unit of a cell, looked for in the cell, then in its header, then in the caption."""
    if read.unit:
        return read.unit, "cell"
    if unit := _only_unit(f"{column['name']} {column['group'] or ''}"):
        return unit, "header"
    if (unit := _only_unit(caption)) and _is_for(column, table, caption):
        return unit, "caption"
    return "", None


_MEASURE_WORDS = set(_MEASURES) | set().union(*_MEASURED.values())


def _is_for(column: dict, table: dict, caption: str) -> bool:
    """« Accuracy (in percent) and parameter count »: the unit is only the one of the accuracy."""
    for match in re.finditer(r"\([^()]*\)|\bin [\w%]+|\bpercentage\b", caption, re.I):
        if _only_unit(match[0]):
            before = set(re.findall(r"\w+", caption[: match.start()].lower())[-2:])
            named = [one for one in table["columns"] if _header_words(one) & before]
            # « Prior work (in percent) » says nothing of the columns that name a measure.
            is_named = any(_header_words(one) & _MEASURE_WORDS for one in table["columns"])
            return column in named if named else not is_named
    return True


def _only_unit(text: str) -> str:
    """A unit written alone, such as « (in percent) » or « (FLOPs) ». Two units settle nothing."""
    found = set()
    for part in re.findall(r"\(([^()]*)\)|\bin ([\w%]+)|\b(percentage)\b", text, re.I):
        words = re.sub(r"^in\s+", "", " ".join(part).strip(), flags=re.I).strip()
        if unit := "%" if words.lower() == "percentage" else unit_named(words):
            found.add(unit)
    if text.strip().endswith("%"):
        found.add("%")
    return found.pop() if len(found) == 1 else ""


def _label(caption: str) -> str | None:
    match = re.match(r"Table\s+([\w.]*\w)", caption, re.I)
    return f"Tableau {match[1]}" if match else None


def _check_others(
    sentence: str,
    others: list[Figure],
    read: list[Figure],
    row: dict,
    table: dict,
    column: int,
    passage: dict,
) -> None:
    """Any other figure of the sentence is a condition: it must be a label or in the caption.

    A figure of the caption counts only with its own word: « un faisceau de 4 » for « beam size 4 ».
    """
    header = table["columns"][column]
    known: list[tuple[Decimal, str]] = [(f.value, f.unit) for f in read[1:]]
    caption = [f for f in figures(passage["text"], "en") if f.kind == "value"]
    doubtful = {f.value for f in caption if doubtful_at(f, passage)}
    said = [f for f in caption if not doubtful_at(f, passage)]
    for text in (row["label"], header["name"], header["group"] or ""):
        known += [(f.value, f.unit) for f in figures(text, "en") if f.kind == "value"]
    for figure in others:
        words = _beside(sentence, figure)
        same = [f for f in said if f.value == figure.value and figure.unit in ("", f.unit)]
        if words & _counted(passage["text"], same):
            continue
        if not any(
            value == figure.value and (not figure.unit or figure.unit == unit)
            for value, unit in known
        ):
            if figure.value in doubtful or may_be_read(figure, passage["numbers"]):
                raise Uncheckable(f"La lecture de « {figure.text} » est douteuse dans la légende")
            raise Withdrawn(f"« {figure.text} » n’est ni dans la case, ni dans la légende")


def _beside(sentence: str, figure: Figure) -> set[str]:
    """What the French word right after a figure, or else right before it, may be in English."""
    after = re.match(r"\s*([^\W\d_]{3,})", sentence[figure.end :])
    before = re.search(r"([^\W\d_]{3,})(?:\s+(?:de|à|est|=))*\s*$", sentence[: figure.start])
    is_noun = after and after[1].lower() not in wording.NEUTRAL
    word = after[1].lower() if is_noun else before[1].lower() if before else ""
    return {word} | wording.meanings(word, _MEASURED) if word else set()


# Two values for the same thing


# A sentence that adds one of these words is not about the cell, unless the table says it too.
_CONDITIONS = frozenset(
    "ensemble ensembles without dev development validation single average averaged half only never "
    "not no cannot unlike than whereas while versus vs compared contrary instead if when after "
    "before trained except until previous previously".split()
)
# Between the last comma and the value, any other word must come from the table.
_USUAL = frozenset(
    "our the this a an of on in to for and model network architecture system approach method "
    "achieves achieve achieved reaches reached obtains obtained has had gets got is was score "
    "scores translation task new".split()
)


def other_value(claim: Claim, passage: dict, article: list[dict]) -> dict | None:
    """Another value printed in the text for the cell of a claim that was found in its table.

    Only a sentence that names the same model, the same measure and the same condition counts, and
    writes « <measure> of <value> ». Nothing found does not prove that the article never differs.
    """
    table = passage["table"]
    row = _row(claim, table)
    column = _column(claim, table)
    header = table["columns"][column]
    cell = next(c for c in row["cells"] if c["column"] == column)
    known = figures(cell["text"], "en")[0]
    for other in article:
        if other["table"] or other["kind"] == "reference" or other["problem"]:
            continue
        for start, sentence in sentences(other["text"]):
            if not _is_about(sentence, row, header, table, passage["text"]):
                continue
            figure = _measured(sentence, header, table, passage["text"])
            if figure is None or figure.unit not in ("", known.unit):
                continue
            if figure.value in {known.value, known.value / 100, known.value * 100}:
                continue  # 80 % and 0.8
            place = Figure(
                figure.value, figure.unit, start + figure.start, start + figure.end, figure.text
            )
            if doubtful_at(place, other):
                continue
            return {
                "passage": other,
                "value": figure.text,
                "claimed": cell["text"],
                "rects": rects_of([place], other),
                "table": None,
                "place": None,
            }
    return None


def table_value(sentence: str, passage: dict, article: list[dict]) -> dict | None:
    """The same, from the other side: the claim gives the value of the text, a table differs.

    The place in the table comes from the passage itself, never from the writer.
    """
    values = [figure for figure in figures(sentence, "fr") if figure.kind == "value"]
    printed = [figure.value for figure in figures(passage["text"], "en")]
    found = []
    for source in article:
        table = source["table"]
        if not table or table["problem"] or source["problem"]:
            continue
        for row in table["rows"]:
            for cell in row["cells"]:
                if row["problem"] or cell["problem"] or cell["doubtful"] or cell["column"] < 0:
                    continue
                if not figures(cell["text"], "en"):
                    continue
                header = table["columns"][cell["column"]]
                place = Claim(
                    sentence, 1, row["label"], header["name"], header["group"] or "", cell["text"]
                )
                try:
                    text = other_value(place, source, [passage])
                    if not text:
                        continue
                    (told,) = figures(text["value"], "en")
                    if printed.count(told.value) > 1 or not any(
                        one.value == told.value and one.unit in ("", told.unit) for one in values
                    ):
                        continue
                    _names_no_other(sentence, place, row, cell["column"], table)
                    texts = _all_texts(source)
                    if wording.absent_name(sentence, texts) or wording.stranger(
                        sentence, values, texts, _MEASURED
                    ):
                        continue
                except (Withdrawn, Uncheckable):
                    continue
                found.append(
                    {
                        "passage": source,
                        "value": cell["text"],
                        "claimed": text["value"],
                        "rects": [cell["rect"]],
                        "table": _label(source["text"]),
                        "place": ", ".join(
                            filter(None, [row["label"], header["group"], header["name"]])
                        ),
                    }
                )
    return found[0] if len(found) == 1 else None


def sentences(text: str) -> list[tuple[int, str]]:
    starts = [0, *(m.end() for m in re.finditer(r"[.!?]\s+(?=[A-Z])", text)), len(text)]
    return [(a, text[a:b]) for a, b in zip(starts, starts[1:], strict=False)]


def _words(text: str) -> set[str]:
    return {squash(word) for word in re.findall(r"\w+", re.sub(r"\[[\d,\s]+\]", "", text))} - {""}


def _is_about(sentence: str, row: dict, header: dict, table: dict, caption: str) -> bool:
    said, own = _words(sentence), _words(row["label"])
    others = [_words(other["label"]) for other in table["rows"] if other is not row]
    twins = [one for one in table["columns"] if one["name"] == header["name"]]
    if len(twins) > 1 and not _words(header["group"] or "") <= said:
        return False
    distinctive = {word for word in own if not any(word in words for words in others)}
    if not distinctive or not distinctive <= said:
        return False
    if not own <= said and not _is_ours(sentence, row["label"], own, distinctive):
        return False
    if not _is_said(_plain(header["name"]), sentence.lower(), ""):
        return False
    pair = _pair_of(header) or _languages(caption)
    if (theirs := _languages(sentence)) and theirs != pair:
        return False
    text = sentence.lower()
    for other in table["columns"]:
        name = _plain(other["name"])
        if name != _plain(header["name"]) and _is_said(name, text, ""):
            return False
    for other in table["rows"]:
        plain = _plain(other["label"])
        if other is not row and plain not in _plain(row["label"]) and _is_said(plain, text, ""):
            return False
    return _is_direct(sentence, distinctive, row, header, table, caption)


def _is_direct(
    sentence: str, distinctive: set[str], row: dict, header: dict, table: dict, caption: str
) -> bool:
    """« On this task, our big model has a score of 41.0 »: nothing else may come in between."""
    figure = _measured(sentence, header, table, caption)
    if figure is None or not _has_condition_of(caption, sentence):
        return False
    end = figure.end
    own = _words(f"{row['label']} {header['name']} {header['group'] or ''}")
    labels = set().union(*(_words(other["label"]) for other in table["rows"]))
    given = (_words(caption) - labels) | own
    after = re.split(r"[,;:.]\s|[,;:.]$", sentence[end:])[0]
    if (_words(sentence[:end]) | _words(after)) & _CONDITIONS - given:
        return False
    *context, main = re.split(r"[,;:]\s", sentence[:end])
    main, before = main[: main.rindex(figure.text)], " ".join(context)
    # « On the WMT 2014 task »: a dataset and its year, when the caption gives the same year.
    if dataset := re.search(r"\b[Oo]n (?:the )?[A-Z][\w-]* ((?:19|20)\d\d)\b", before):
        if not _is_other_year(dataset[1], caption):
            before = before.replace(dataset[0], "")
    languages = {word for word in _words(sentence) if _languages(word)}
    measure = {_measure_of(header, table, caption) or ""}
    known = given | _USUAL | languages | measure
    if len(context) > 1 or not _words(before) <= known:
        return False
    if not _is_plain_end(sentence[end:], known):
        return False
    return distinctive <= _words(main) <= known


# What a caption may say of the way the values were obtained. The text must say it too.
_SETTINGS = frozenset(
    "dev development validation ensemble ensembles single averaged average without".split()
)


def _has_condition_of(caption: str, sentence: str) -> bool:
    """« BLEU on newstest2013 »: a sentence that names no test set may be about another one."""
    caption = re.sub(r"^\s*Table\s+[\w.]*\w[.:]?|\[[\d,\s]+\]", " ", caption, flags=re.I)
    if not set(re.findall(r"\d+", caption)) <= set(re.findall(r"\d+", sentence)):
        return False
    said = _words(sentence)
    names = re.findall(r"\b[Oo]n (?:the )?([A-Z][\w-]*)", caption)
    if any(not _languages(name) and not _words(name) <= said for name in names):
        return False
    return _words(caption) & _SETTINGS <= said


def _is_other_year(year: str, caption: str) -> bool:
    return year not in caption


# « …of 41.0, outperforming all of the previous models » adds no condition to the value.
_COMMENT = re.compile(
    r"(?:outperforming|surpassing|exceeding|beating|improving(?! to\b)|establishing)\b"
)
_LIMIT = re.compile(
    r"\b(?:with|without|on|for|when|if|using|after|before|under|only|once|while|but)\b", re.I
)


def _is_plain_end(rest: str, known: set[str]) -> bool:
    """What follows the value may not limit it: « 41.0 with beam size 8 », « on the dev set »."""
    first, *others = re.split(r"[,;:]\s", rest)
    known = known | {"today", "now", "here", "at", "low", "lower", "cost"}
    if not _words(first) <= known:
        return False
    return not others or bool(_COMMENT.match(others[0].strip()) and not _LIMIT.search(rest))


def _is_ours(sentence: str, label: str, own: set[str], distinctive: set[str]) -> bool:
    """« Our big model » is the row « Transformer (big) ». « Our big LSTM » is another model."""
    if re.search(r"\[\d", label):
        return False  # the row of a cited article
    return any(
        distinctive <= _words(match[1]) <= own
        for match in re.finditer(
            r"\bour\s+((?:[\w()-]+\s+){0,4}?)(?:model|network|architecture|system|approach|method)\b",
            sentence,
            re.I,
        )
    )


def _measure_of(header: dict, table: dict, caption: str) -> str | None:
    """Named by the header. The caption speaks for all the columns only when they have no group."""
    names_given = f"{header['group'] or ''} {header['name']}".lower()
    has_groups = any(column["group"] for column in table["columns"])
    for text in (names_given, "" if has_groups else caption.lower()):
        for measure in _MEASURES:
            if re.search(rf"\b{measure}\b", text):
                return measure
    return None


def _measured(sentence: str, header: dict, table: dict, caption: str) -> Figure | None:
    """The one value written right after the name of the measure."""
    measure = _measure_of(header, table, caption)
    if measure is None:
        return None
    ends = [
        match.end()
        for match in re.finditer(
            rf"\b{measure}(?:\s+scores?)?\s+(?:of|is|was|reaches|=)\s+", sentence, re.I
        )
    ]
    found = [f for f in figures(sentence, "en") if f.kind == "value" and f.start in ends]
    return found[0] if len(found) == 1 else None
