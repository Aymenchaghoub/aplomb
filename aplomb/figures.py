"""Read the figures of a French or of an English sentence, with their unit (ADR 0004).

Only the value counts: « huit », « eight » and « 8 » are the same figure. Nothing is ever rounded.
"""

from __future__ import annotations

import re
import unicodedata
from dataclasses import dataclass
from decimal import Decimal

MINUS = "-−–"
_SPACE = r"[ \u00a0\u202f\u2009]"

# Written unit, in either language, and the name shown to the reader.
UNITS = {
    "%": "%",
    "percent": "%",
    "per cent": "%",
    "pour cent": "%",
    "points de pourcentage": "points de pourcentage",
    "point de pourcentage": "points de pourcentage",
    "percentage points": "points de pourcentage",
    "percentage point": "points de pourcentage",
    "to": "To",
    "tb": "To",
    "go": "Go",
    "gb": "Go",
    "gib": "Gio",
    "mo": "Mo",
    "mb": "Mo",
    "mib": "Mio",
    "ko": "ko",
    "kb": "ko",
    "kilooctets": "ko",
    "kilobytes": "ko",
    "mégaoctets": "Mo",
    "megabytes": "Mo",
    "gigaoctets": "Go",
    "gigabytes": "Go",
    "téraoctets": "To",
    "terabytes": "To",
    "kbit": "kbit",
    "mbit": "Mbit",
    "gbit": "Gbit",
    "gbps": "Gbit/s",
    "mbps": "Mbit/s",
    "octets": "octets",
    "octet": "octets",
    "bytes": "octets",
    "byte": "octets",
    "bits": "bits",
    "bit": "bits",
    "ms": "ms",
    "millisecondes": "ms",
    "milliseconds": "ms",
    "milliseconde": "ms",
    "millisecond": "ms",
    "µs": "µs",  # micro sign
    "μs": "µs",  # Greek letter
    "microsecondes": "µs",
    "microseconds": "µs",
    "ns": "ns",
    "nanosecondes": "ns",
    "nanoseconds": "ns",
    "secondes": "s",
    "seconde": "s",
    "seconds": "s",
    "second": "s",
    "sec": "s",
    "s": "s",
    "minutes": "min",
    "minute": "min",
    "min": "min",
    "heures": "h",
    "heure": "h",
    "hours": "h",
    "hour": "h",
    "h": "h",
    "jours": "jours",
    "jour": "jours",
    "days": "jours",
    "day": "jours",
    "semaines": "semaines",
    "semaine": "semaines",
    "weeks": "semaines",
    "week": "semaines",
    "mois": "mois",
    "months": "mois",
    "month": "mois",
    "ans": "ans",
    "années": "ans",
    "année": "ans",
    "years": "ans",
    "year": "ans",
    "fois": "fois",
    "times": "fois",
    "×": "fois",
    "x": "fois",
    "kwh": "kWh",
    "watts": "W",
    "watt": "W",
    "kw": "kW",
    "kilowatts": "kW",
    "megawatts": "MW",
    "mégawatts": "MW",
    "hz": "Hz",
    "khz": "kHz",
    "mhz": "MHz",
    "ghz": "GHz",
    "euros": "€",
    "€": "€",
    "dollars": "$",
    "$": "$",
    "flops": "FLOPs",
    "flop": "FLOPs",
}
# « M » and « B » are read as in English: a billion is a « milliard ».
MULTIPLIERS = {
    "k": 10**3,
    "K": 10**3,
    "M": 10**6,
    "B": 10**9,
    "T": 10**12,
    "mille": 10**3,
    "thousand": 10**3,
    "million": 10**6,
    "millions": 10**6,
    "milliard": 10**9,
    "milliards": 10**9,
    "billion": 10**9,
    "billions": 10**9,
    "trillion": 10**12,
    "trillions": 10**12,
}
_FRENCH_UNITS = (
    "zéro un deux trois quatre cinq six sept huit neuf dix onze douze treize quatorze quinze seize"
)
_ENGLISH_UNITS = (
    "zero one two three four five six seven eight nine ten eleven twelve thirteen fourteen fifteen"
    " sixteen seventeen eighteen nineteen"
)
_FRENCH = {word: value for value, word in enumerate(_FRENCH_UNITS.split())} | {
    "une": 1,
    "dix-sept": 17,
    "dix-huit": 18,
    "dix-neuf": 19,
    "vingt": 20,
    "trente": 30,
    "quarante": 40,
    "cinquante": 50,
    "soixante": 60,
    "quatre-vingts": 80,
    "cent": 100,
    "mille": 1000,
}
_ENGLISH = {word: value for value, word in enumerate(_ENGLISH_UNITS.split())} | {
    "both": 2,
    "a": 1,
    "an": 1,
    "twenty": 20,
    "thirty": 30,
    "forty": 40,
    "fifty": 50,
    "sixty": 60,
    "seventy": 70,
    "eighty": 80,
    "ninety": 90,
    "hundred": 100,
    "thousand": 1000,
}
# Not figures, unless a unit follows (ADR 0004): « une couche », « one layer ».
_ARTICLES = {"un", "une", "a", "an", "one"}
_BOUNDS = {
    "<": "<",
    "≤": "<",
    ">": ">",
    "≥": ">",
    "~": "~",
    "≈": "~",
    "moins de": "<",
    "inférieur à": "<",
    "inférieure à": "<",
    "au plus": "<",
    "jusqu’à": "<",
    "less than": "<",
    "fewer than": "<",
    "below": "<",
    "under": "<",
    "at most": "<",
    "up to": "<",
    "plus de": ">",
    "supérieur à": ">",
    "supérieure à": ">",
    "au moins": ">",
    "more than": ">",
    "over": ">",
    "above": ">",
    "at least": ">",
    "environ": "~",
    "près de": "~",
    "presque": "~",
    "about": "~",
    "around": "~",
    "approximately": "~",
    "roughly": "~",
    "nearly": "~",
    "almost": "~",
}
_PLACES = {
    "table": "table",
    "tables": "table",
    "tableau": "table",
    "tableaux": "table",
    "figure": "figure",
    "figures": "figure",
    "fig": "figure",
    "section": "section",
    "sections": "section",
    "equation": "equation",
    "équation": "equation",
    "eq": "equation",
    "éq": "equation",
    "algorithm": "algorithm",
    "algorithme": "algorithm",
    "appendix": "appendix",
    "annexe": "appendix",
    "page": "page",
}
_POWER = rf"(?:{_SPACE}?[×·⋅x]{_SPACE}?10\^?(?P<power>[{MINUS}⁻]?[\d⁰¹²³⁴-⁹]+))"
_SHAPES = {
    "fr": rf"\d{{1,3}}(?:{_SPACE}\d{{3}})+(?:[.,]\d+)?|\d+(?:[.,]\d+)?",
    "en": r"\d{1,3}(?:,\d{3})+(?:\.\d+)?|\d+(?:\.\d+)?|\.\d+",
}
_ORDINAL = re.compile(r"(?:st|nd|rd|th|er|re|e|ème|ère|nde)\b")


@dataclass(frozen=True)
class Figure:
    value: Decimal
    unit: str
    start: int
    end: int
    text: str
    kind: str = "value"  # value, citation, or the name of a place such as « table »
    bound: str = ""  # « less than », « more than », « about »
    name: str = ""  # the word before and the figure, glued: « guanaco33b »

    @property
    def key(self) -> tuple[str, Decimal]:
        return self.kind, self.value


def squash(text: str) -> str:
    """Letters and digits only, to compare names: « GPT-4 » and « gpt 4 » are the same."""
    text = unicodedata.normalize("NFKD", text).lower()
    return "".join(char for char in text if char.isalnum())


def _lower(text: str) -> str:
    return text.lower().replace("'", "’")


def _longest_first(words) -> str:
    return "|".join(re.escape(word) for word in sorted(words, key=len, reverse=True))


_UNIT = re.compile(rf"{_SPACE}?-?(?P<unit>{_longest_first(UNITS)})(?![\w])", re.I)
_GLUED_UNIT = re.compile(rf"{_SPACE}?(?P<unit>[%€$×])")
_MULTIPLIER = re.compile(rf"{_SPACE}?(?P<many>{_longest_first(MULTIPLIERS)})(?![\w])")
_BOUND = re.compile(rf"(?:^|[^\w])(?P<bound>{_longest_first(_BOUNDS)})\s*(?:d’|de |of )?\s*$", re.I)
_PLACE = re.compile(
    rf"\b(?P<place>{_longest_first(_PLACES)})\.?\s*\(?(?:[A-Z]?[\d.]+,?\s*(?:et|and|&)?\s*)*$", re.I
)


_NAME = re.compile(r"(?<![\w])[^\W\d_][\w]*(?:-?\d[\w.]*\w|-?\d)(?:-[\w]+)*")
_WORD = re.compile(r"[^\s()\[\]«»,;:!?]+")


def names(text: str) -> list[str]:
    """Names that hold a digit, such as « A2C », « GPT-4 » or « NF4 ». They are not figures."""
    return _NAME.findall(text)


def words_with_digits(text: str) -> set[str]:
    return {squash(word) for word in _WORD.findall(text) if re.search(r"\d", word)}


def unread(text: str, found: list[Figure]) -> list[str]:
    """The words whose digits are neither a figure nor a name: « 4h30 », « 3D », « 6e »."""
    spans = [(figure.start, figure.end) for figure in found]
    spans += [match.span() for match in _NAME.finditer(text)]
    return [
        word[0].strip(".’'")
        for word in _WORD.finditer(text)
        if any(
            not any(start <= word.start() + digit.start() < end for start, end in spans)
            for digit in re.finditer(r"\d", word[0])
        )
    ]


def figures(text: str, language: str) -> list[Figure]:
    """Every figure of the text, in order. « language » is « fr » or « en »."""
    found = _digits(text, language)
    taken = [(figure.start, figure.end) for figure in found]
    for figure in _letters(text, language):
        if not any(start < figure.end and figure.start < end for start, end in taken):
            found.append(figure)
    return sorted(found, key=lambda figure: figure.start)


def _digits(text: str, language: str) -> list[Figure]:
    pattern = re.compile(
        rf"(?<![\w.])(?P<sign>(?<![\d\w)\]])[{MINUS}+])?(?P<number>{_SHAPES[language]})"
        rf"(?P<fraction>/\d+(?![\d/]))?{_POWER}?(?P<exponent>e[{MINUS}+]?\d+)?"
    )
    found: list[Figure] = []
    at = 0
    while match := pattern.search(text, at):
        at = match.end()
        start, end = match.span()
        before = text[:start]
        if re.search(r"[^\W\d_]-$", before) or re.search(r"[^\W\d_]$", before):
            continue  # a piece of a name
        if _ORDINAL.match(text, end):
            continue
        value = _value(match, language)
        multiplier = _MULTIPLIER.match(text, end)
        if multiplier:
            value *= MULTIPLIERS[multiplier["many"]]
            end = multiplier.end()
        unit = _UNIT.match(text, end) or _GLUED_UNIT.match(text, end)
        name = ""
        if unit and not (unit["unit"] in {"x", "×"} and re.match(r"\s*\d", text[unit.end() :])):
            name = UNITS[unit["unit"].lower()]
            end = unit.end()
        elif end < len(text) and (text[end].isalpha() or text[end] == "_"):
            continue  # « 3D »: a piece of a word
        found.append(_figure(text, start, end, value, name))
        at = max(at, end)
    return found


def _value(match: re.Match, language: str) -> Decimal:
    number = re.sub(_SPACE, "", match["number"])
    number = number.replace(",", "." if language == "fr" else "")
    value = Decimal(number)
    if match["fraction"] and int(match["fraction"][1:]):
        value /= int(match["fraction"][1:])
    if match["power"]:
        value = value.scaleb(int(_plain(match["power"])))
    if match["exponent"]:
        value = value.scaleb(int(_plain(match["exponent"][1:])))
    return -value if match["sign"] and match["sign"] in MINUS else value


def _plain(power: str) -> str:
    digits = unicodedata.normalize("NFKC", power)
    return re.sub(rf"[{MINUS}]", "-", digits)


def _letters(text: str, language: str) -> list[Figure]:
    words = _FRENCH if language == "fr" else _ENGLISH
    found = []
    word = f"(?:{_longest_first(words)})"
    pattern = rf"(?<![\w-]){word}(?:[ -](?:et[ -])?{word})*(?![\w])"
    for match in re.finditer(pattern, text, re.I):
        spelled = match[0].lower()
        end = match.end()
        unit = _UNIT.match(text, end)
        is_article = spelled in _ARTICLES
        if is_article and (not unit or unit["unit"].lower() in {"x", "s", "h", "fois", "times"}):
            continue
        value = _spelled(spelled, words)
        if value is None:
            continue
        if not is_article and (multiplier := _MULTIPLIER.match(text, end)):
            value *= MULTIPLIERS[multiplier["many"]]
            end = multiplier.end()
            unit = _UNIT.match(text, end)
        name = UNITS[unit["unit"].lower()] if unit else ""
        found.append(_figure(text, match.start(), unit.end() if unit else end, value, name))
    return found


def _spelled(text: str, words: dict[str, int]) -> Decimal | None:
    if text in words:
        return Decimal(words[text])
    total = current = 0
    for part in re.split(r"[ -]", text.replace("quatre-vingt", "quatrevingt")):
        if part in {"et", ""}:
            continue
        value = 80 if part in {"quatrevingt", "quatrevingts"} else words.get(part)
        if value is None:
            return None
        if value in {100, 1000}:
            current = max(current, 1) * value
            if value == 1000:
                total, current = total + current, 0
        else:
            current += value
    return Decimal(total + current)


def _figure(text: str, start: int, end: int, value: Decimal, unit: str) -> Figure:
    before = _lower(text[:start])
    kind = "value"
    if place := _PLACE.search(before):
        kind = _PLACES[place["place"]]
    elif re.search(r"\[[\d\s,–-]*$", before) and re.match(r"[\d\s,–-]*\]", text[end:]):
        kind = "citation"
    elif 1900 <= value <= 2100 and re.search(r"(?:al\.?|[^\W\d_]),?\s*\(?$", before):
        is_cited = re.search(r"\($|\([^)]*[^\W\d_],\s*$", before) and re.match(
            r"[a-z]?[);,]", text[end:]
        )
        kind = "citation" if is_cited else "value"
    bound = _BOUND.search(before)
    word = re.search(r"([^\W\d_][\w-]*)[ \u00a0-]$", text[:start])
    glued = squash(f"{word[1]}{text[start:end]}") if word and word[1][:1].isupper() else ""
    sign = _BOUNDS[bound["bound"]] if bound else ""
    return Figure(value, unit, start, end, text[start:end], kind, sign, glued)
