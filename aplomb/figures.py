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

# Symbols are read with their capitals: a « MW » is not a « mW », and « to » is an English word.
_SYMBOLS = {
    symbol: name
    for name, symbols in {
        "To": "TB tb",
        "Go": "GB gb",
        "Mo": "MB mb",
        "ko": "KB kB",
        "Tio": "TiB",
        "Gio": "GiB",
        "Mio": "MiB",
        "kbit": "kbit kb Kb",
        "Mbit": "Mbit Mb",
        "Gbit": "Gbit Gb",
        "kbit/s": "kbps Kbps",
        "Mbit/s": "Mbps",
        "Gbit/s": "Gbps",
        "Tbit/s": "Tbps",
        "ms": "ms",
        "µs": "µs μs",  # micro sign, then Greek letter
        "ns": "ns",
        "s": "s",
        "min": "min",
        "h": "h",
        "mW": "mW",
        "W": "W",
        "kW": "kW KW",
        "MW": "MW",
        "GW": "GW",
        "Wh": "Wh",
        "kWh": "kWh KWh",
        "MWh": "MWh",
        "mV": "mV",
        "V": "V",
        "kV": "kV",
        "Hz": "Hz",
        "kHz": "kHz KHz",
        "MHz": "MHz",
        "GHz": "GHz",
        "mg": "mg",
        "kg": "kg",
        "mm": "mm",
        "cm": "cm",
        "km": "km",
        "dB": "dB",
        "°C": "°C",
        "fois": "× x X",
    }.items()
    for symbol in symbols.split()
}
_FRENCH_SYMBOLS = {
    "To": "To", "Go": "Go", "go": "Go", "Mo": "Mo", "mo": "Mo", "Ko": "ko", "ko": "ko",
    "Tio": "Tio", "Gio": "Gio", "Mio": "Mio",
}  # fmt: skip
# Written in full, in either language, and the name shown to the reader.
_UNIT_WORDS = {
    word: name
    for name, words in {
        "%": "%|percent|per cent|pour cent|pourcents|pourcent",
        "points de pourcentage": "points de pourcentage|point de pourcentage"
        "|percentage points|percentage point",
        "octets": "octets|octet|bytes|byte",
        "bits": "bits|bit",
        "ko": "kilooctets|kilobytes",
        "Mo": "mégaoctets|megabytes",
        "Go": "gigaoctets|gigabytes",
        "To": "téraoctets|terabytes",
        "ms": "millisecondes|milliseconde|milliseconds|millisecond",
        "µs": "microsecondes|microseconde|microseconds|microsecond",
        "ns": "nanosecondes|nanoseconde|nanoseconds|nanosecond",
        "s": "secondes|seconde|seconds|second|sec",
        "min": "minutes|minute",
        "h": "heures|heure|hours|hour",
        "jours": "jours|jour|days|day",
        "semaines": "semaines|semaine|weeks|week",
        "mois": "mois|months|month",
        "ans": "ans|années|année|years|year",
        "fois": "fois|times",
        "W": "watts|watt",
        "kW": "kilowatts|kilowatt",
        "MW": "mégawatts|mégawatt|megawatts|megawatt",
        "V": "volts|volt",
        "J": "joules|joule",
        "kJ": "kilojoules|kilojoule",
        "kg": "kilogrammes|kilogramme|kilograms|kilogram|kilos|kilo",
        "km": "kilomètres|kilomètre|kilometers|kilometer|kilometres|kilometre",
        "degrés": "degrés|degré|degrees|degree",
        "€": "€|euros|euro",
        "$": "$|dollars|dollar",
        "FLOPs": "flops|flop",
        "MFLOPs": "mflops",
        "GFLOPs": "gflops",
        "TFLOPs": "tflops",
        "PFLOPs": "pflops",
    }.items()
    for word in words.split("|")
}
# « M » and « B » are read as in English: an English billion is a « milliard ».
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
# The same word is a thousand or a million times more in French.
_FRENCH_MULTIPLIERS = MULTIPLIERS | {
    "billion": 10**12,
    "billions": 10**12,
    "trillion": 10**18,
    "trillions": 10**18,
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
    "septante": 70,
    "huitante": 80,
    "octante": 80,
    "nonante": 90,
    "quatre-vingt": 80,
    "quatre vingts": 80,
    "quatre vingt": 80,
    "cent": 100,
    "cents": 100,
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
# To see a sign before a number in letters: « moins huit ».
FRENCH_NUMBERS = sorted(set(_FRENCH) - {"un", "une"}, key=len, reverse=True)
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
    "inférieurs à": "<",
    "inférieures à": "<",
    "moins que": "<",
    "en dessous de": "<",
    "au-dessous de": "<",
    "sous": "<",
    "lower than": "<",
    "smaller than": "<",
    "worse than": "<",
    "au plus": "<",
    "au maximum": "<",
    "maximum": "<",
    "maximum de": "<",
    "at most": "<",
    "a maximum of": "<",
    "au minimum": ">",
    "minimum": ">",
    "minimum de": ">",
    "au-delà de": ">",
    "au delà de": ">",
    "a minimum of": ">",
    "jusqu’à": "<",
    "less than": "<",
    "fewer than": "<",
    "below": "<",
    "under": "<",
    "up to": "<",
    "plus de": ">",
    "supérieur à": ">",
    "supérieure à": ">",
    "supérieurs à": ">",
    "supérieures à": ">",
    "plus que": ">",
    "mieux que": ">",
    "meilleur que": ">",
    "meilleure que": ">",
    "au-dessus de": ">",
    "dépasse": ">",
    "dépassent": ">",
    "dépassant": ">",
    "dépassé": ">",
    "excède": ">",
    "excèdent": ">",
    "greater than": ">",
    "higher than": ">",
    "larger than": ">",
    "better than": ">",
    "exceeds": ">",
    "exceed": ">",
    "exceeded": ">",
    "exceeding": ">",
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
_RAISED = re.compile(rf"\^[{MINUS}]?\d+|[⁻]?[⁰¹²³⁴-⁹]+")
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


def _unit_pattern(symbols: dict[str, str]) -> re.Pattern:
    words = _longest_first(_UNIT_WORDS)
    return re.compile(
        rf"{_SPACE}?-?(?P<unit>(?i:{words})|{_longest_first(symbols)})(?![\w’'])"
        r"(?P<rate>/[^\W\d_]+)?"
    )


_UNITS = {
    "fr": _unit_pattern(_SYMBOLS | _FRENCH_SYMBOLS),
    "en": _unit_pattern(_SYMBOLS),
}
# « 21 tokens/s »: the word before the bar is not a unit, the whole is one.
_RATE = re.compile(rf"{_SPACE}?(?P<rate>(?!et/|ou/|and/|or/)[^\W\d_]+/[^\W\d_]+)")
_GLUED_UNIT = re.compile(rf"{_SPACE}?(?P<unit>[%€$×])")
_MULTIPLIER = re.compile(rf"{_SPACE}?(?P<many>{_longest_first(MULTIPLIERS)})(?![\w])")
_BOUND = re.compile(
    rf"(?:^|[^\w])(?P<bound>{_longest_first(_BOUNDS)})\s*(?:d’|de |des |les |of |the )?\s*$", re.I
)
_PLACE = re.compile(
    rf"\b(?P<place>{_longest_first(_PLACES)})\.?\s*\(?(?:[A-Z]?[\d.]+,?\s*(?:et|and|&)?\s*)*$", re.I
)


_NAME = re.compile(r"(?<![\w])[^\W\d_][\w]*(?:-?\d[\w.]*\w|-?\d)(?:-[\w]+)*")
_WORD = re.compile(r"[^\s()\[\]«»,;:!?]+")


def names(text: str) -> list[str]:
    """Names that hold a digit, such as « A2C », « GPT-4 » or « NF4 ». They are not figures."""
    return _NAME.findall(text)


def word_key(word: str) -> str:
    """To compare two words with digits. « 8² » is not « 82 »."""
    return word.lower() if any(c.isnumeric() and not c.isdecimal() for c in word) else squash(word)


def words_with_digits(text: str) -> set[str]:
    return {word_key(word) for word in _WORD.findall(text) if any(c.isnumeric() for c in word)}


def unit_named(text: str) -> str:
    """The unit written alone, such as « percent » or « kW ». Empty when it is not one."""
    text = text.strip()
    return (_SYMBOLS | _FRENCH_SYMBOLS).get(text) or _UNIT_WORDS.get(text.lower(), "")


def _unit_after(text: str, at: int, language: str) -> tuple[str, int]:
    """The unit written right after a figure, and where it ends."""
    if match := _UNITS[language].match(text, at) or _GLUED_UNIT.match(text, at):
        written = match["unit"]
        if not (written in {"x", "X", "×"} and re.match(r"\s*\d", text[match.end() :])):
            rate = match.groupdict().get("rate") or ""
            seconds = {"/sec", "/second", "/seconde"}
            return unit_named(written) + ("/s" if rate.lower() in seconds else rate), match.end()
    if match := _RATE.match(text, at):
        return match["rate"].lower(), match.end()
    return "", at


def unread(text: str, found: list[Figure]) -> list[str]:
    """The words whose digits are neither a figure nor a name: « 4h30 », « 3D », « 6e », « ½ »."""
    spans = [(figure.start, figure.end) for figure in found]
    spans += [match.span() for match in _NAME.finditer(text)]
    return [
        word[0].strip(".’'")
        for word in _WORD.finditer(text)
        if any(
            char.isnumeric() and not any(start <= at < end for start, end in spans)
            for at, char in enumerate(word[0], word.start())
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
    sign = rf"(?<![\d\w)\]])[{MINUS}+]"
    if language == "fr":  # « − 41,8 » and « moins 41,8 », but neither « 8 − 4 » nor « au moins 8 »
        sign += r"|(?<!\d\s)(?<=\s)−\s|(?<!(?i:au|ou|du)\s)(?i:moins)\s"
    pattern = re.compile(
        rf"(?<![\w.])(?P<sign>{sign})?(?P<number>{_SHAPES[language]})"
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
        if raised := _RAISED.match(text, end):
            if match["number"] != "10" or match["power"] or match["exponent"]:
                at = raised.end()
                continue  # « 8² » is neither 8 nor 2
            end = raised.end()
        if match["fraction"] and not int(match["fraction"][1:]):
            continue  # « 8/0 » is no number
        value = _value(match, language)
        if raised:
            value = value.scaleb(int(_plain(raised[0].lstrip("^"))) - 1)
        multiplier = _MULTIPLIER.match(text, end)
        if multiplier:
            value *= _times(multiplier["many"], language)
            end = multiplier.end()
        name, end = _unit_after(text, end, language)
        if not name and end < len(text) and (text[end].isalpha() or text[end] == "_"):
            continue  # « 3D »: a piece of a word
        found.append(_figure(text, start, end, value, name))
        at = max(at, end)
    return found


def _times(word: str, language: str) -> int:
    return (_FRENCH_MULTIPLIERS if language == "fr" else MULTIPLIERS)[word]


def _value(match: re.Match, language: str) -> Decimal:
    number = re.sub(_SPACE, "", match["number"])
    number = number.replace(",", "." if language == "fr" else "")
    value = Decimal(number)
    if match["fraction"]:
        value /= int(match["fraction"][1:])
    if match["power"]:
        value = value.scaleb(int(_plain(match["power"])))
    if match["exponent"]:
        value = value.scaleb(int(_plain(match["exponent"][1:])))
    sign = (match["sign"] or "").strip().lower()
    return -value if sign and sign in {*MINUS, "moins"} else value


def _plain(power: str) -> str:
    digits = unicodedata.normalize("NFKC", power)
    return re.sub(rf"[{MINUS}]", "-", digits)


def _letters(text: str, language: str) -> list[Figure]:
    words = _FRENCH if language == "fr" else _ENGLISH
    link = "et" if language == "fr" else "and"
    word = f"(?:{_longest_first(words)})"
    found = []
    for run in re.finditer(rf"(?<![\w-]){word}(?:[ -](?:{link}[ -])?{word})*(?![\w])", text, re.I):
        parts = list(re.finditer(rf"(?:{word}|{link})(?![\w])", run[0], re.I))
        values = [words.get(part[0].lower()) for part in parts]
        at = 0
        while at < len(parts):
            value, after = _spelled(values, at, language)
            if value is None:
                at += 1
                continue
            start, end = run.start() + parts[at].start(), run.start() + parts[after - 1].end()
            at = after
            if figure := _lettered(text, start, end, Decimal(value), language):
                found.append(figure)
    return found


def _lettered(text: str, start: int, end: int, value: Decimal, language: str) -> Figure | None:
    multiplier = _MULTIPLIER.match(text, end)
    if text[start:end].lower() in _ARTICLES and not (multiplier and len(multiplier["many"]) > 1):
        unit, after = _unit_after(text, end, language)
        is_short = len(text[end:after].strip()) == 1 and unit not in {"%", "€", "$"}
        if not unit or unit == "fois" or is_short or "/" in unit:
            return None
    elif multiplier:
        value *= _times(multiplier["many"], language)
        end = multiplier.end()
    unit, end = _unit_after(text, end, language)
    return _figure(text, start, end, value, unit)


# The words of a number, from « values[at] ». None stands for « et » or « and ».
# « deux et six » or « deux ou trois » are two numbers: only what makes one number is put together.
_Values = list[int | None]


def _spelled(values: _Values, at: int, language: str) -> tuple[int | None, int]:
    if values[at] == 1000:
        value, at = 1, at
    else:
        value, at = _below_thousand(values, at, language)
        if value is None or _at(values, at) != 1000:
            return value, at
    value, at = value * 1000, at + 1
    rest, after = _rest(values, at, language, _below_thousand)
    return (value + rest, after) if rest else (value, at)


def _at(values: _Values, at: int) -> int | None:
    return values[at] if at < len(values) else None


def _rest(values: _Values, at: int, language: str, read) -> tuple[int | None, int]:
    """What follows « cent » or « mille ». English adds « and »."""
    if language == "en" and at + 1 < len(values) and values[at] is None:
        at += 1
    if _at(values, at) in {None, 1000}:
        return None, at
    return read(values, at, language)


def _below_thousand(values: _Values, at: int, language: str) -> tuple[int | None, int]:
    if values[at] == 100:
        value = 1
    else:
        value, at = _below_hundred(values, at, language)
        if value is None or not 1 <= value <= 19 or _at(values, at) != 100:
            return value, at
    value, at = value * 100, at + 1
    rest, after = _rest(values, at, language, _below_hundred)
    return (value + rest, after) if rest else (value, at)


def _below_hundred(values: _Values, at: int, language: str) -> tuple[int | None, int]:
    value = values[at]
    if value is None or value >= 100:
        return None, at
    at += 1
    if value < 20:
        return value, at
    is_french = language == "fr"
    if is_french and at + 1 < len(values) and values[at] is None:
        if values[at + 1] == 1 or (value == 60 and values[at + 1] == 11):
            return value + values[at + 1], at + 2
        return value, at
    after = _at(values, at)
    most = 19 if is_french and value in {60, 80} else 9
    if after is not None and 1 <= after <= most:
        return value + after, at + 1
    return value, at


# « 8 GPU au maximum », « more GPUs than 8 ».
_BOUND_AFTER = re.compile(
    r"^\s*,?\s*(?:[^\W\d_][\w’'-]*\s+){0,3}?(?:(?P<most>au maximum|au plus|ou moins|at most"
    r"|or fewer|or less|maximum)|(?P<least>au minimum|au moins|ou plus|at least|or more|minimum))\b"
    r"(?!\s+(?:\d|de\b|d’|of\b|un|deux|trois|quatre|cinq|six|sept|huit|neuf|dix|two|three))",
    re.I,
)
_BOUND_THAN = re.compile(
    r"\b(?:(?P<least>plus|davantage|supérieure?s?|more|higher|greater)"
    r"|(?P<most>moins|inférieure?s?|less|fewer|lower))\b[^.;:,]{0,40}\b(?:que|qu’|than)\s*$",
    re.I,
)


def _far_bound(text: str, start: int, end: int) -> str:
    found = _BOUND_AFTER.match(text[end:]) or _BOUND_THAN.search(_lower(text[:start]))
    return "" if not found else "<" if found["most"] else ">"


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
    sign = _BOUNDS[bound["bound"]] if bound else _far_bound(text, start, end)
    return Figure(value, unit, start, end, text[start:end], kind, sign, glued)
