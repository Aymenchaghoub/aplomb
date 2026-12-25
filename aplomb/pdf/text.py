"""Characters, lines and numbers of a page, with their place.

The raw text is what the PDF contains and is never changed. The restored text is what the reader
sees: a power is written « 10^18 » when the size, the height and the context all show it (ADR 0001).
"""

from __future__ import annotations

import re
import unicodedata
from collections import Counter
from collections.abc import Sequence
from dataclasses import dataclass, field
from itertools import groupby

import numpy as np
import pymupdf

_INVISIBLE = 3  # the rendering mode of the PDF format that draws nothing
_INK_SCALE = 100 / 72
_LONGEST_SIDE = 3000  # pixels: a PDF may announce a page of several metres
_LEAST_CONTRAST = 24  # out of 255: a pale grey note is still read
SMALL = 0.85  # a script character is smaller than this share of its neighbour
LIGATURES = {"ﬀ": "ff", "ﬁ": "fi", "ﬂ": "fl", "ﬃ": "ffi", "ﬄ": "ffl"}
TIMES = ("×", "·", "⋅")
MINUS = "−–-"  # the hyphen stays last: these characters go into regular expressions

Box = tuple[float, float, float, float]


@dataclass(slots=True)
class Char:
    text: str
    index: int  # rank in the extraction order of the page
    line: int
    block: int
    box: Box
    baseline: float
    size: float
    bold: bool
    linked: bool

    @property
    def middle(self) -> float:
        return (self.box[0] + self.box[2]) / 2


@dataclass(slots=True)
class Number:
    """A number of the text. When its reading is doubtful, `readings` lists what it may be."""

    text: str
    start: int
    end: int
    chars: list[Char]
    doubtful: bool = False
    readings: list[str] = field(default_factory=list)


def union(boxes: Sequence[Box]) -> Box:
    return (
        min(box[0] for box in boxes),
        min(box[1] for box in boxes),
        max(box[2] for box in boxes),
        max(box[3] for box in boxes),
    )


def overlap(a: Box, b: Box) -> float:
    """Shared width. Negative when a gap separates the boxes."""
    return min(a[2], b[2]) - max(a[0], b[0])


def zone(chars: Sequence[Char]) -> Box:
    """Box of characters set on one line.

    Letters and digits alone give the height. Operators such as « · » come from a symbol font whose
    declared box reaches the next line, although the sign itself does not.
    """
    box = union([char.box for char in chars])
    tall = [char.box for char in chars if char.text.isalnum()]
    if tall:
        box = (box[0], min(b[1] for b in tall), box[2], max(b[3] for b in tall))
    return box


def main_size(chars: Sequence[Char]) -> float:
    sizes = Counter(round(char.size, 1) for char in chars)
    return max(sizes, key=lambda size: (sizes[size], size))


class _Ink:
    """What can be seen on the page. A PDF may hold text that is white, transparent or covered.

    Nothing invisible may become a proof, or be given to the writer as if the authors had printed
    it. A text layer added to a scan is left out too: its figures are guesses.
    """

    def __init__(self, page: pymupdf.Page) -> None:
        self._unseen = {
            (round(char[2][0], 1), round(char[2][1], 1))
            for span in page.get_texttrace()
            if span["type"] == _INVISIBLE or span["opacity"] < 0.1
            for char in span["chars"]
        }
        scale = min(_INK_SCALE, _LONGEST_SIDE / max(page.rect.width, page.rect.height, 1))
        zoom = pymupdf.Matrix(scale, scale)
        pixels = page.get_pixmap(matrix=zoom, colorspace=pymupdf.csGRAY, annots=False)
        self._shades = np.frombuffer(pixels.samples, np.uint8).reshape(pixels.h, pixels.stride)
        self._place = page.rotation_matrix * zoom

    def shows(self, word: Sequence[Char]) -> bool:
        if any((round(c.box[0], 1), round(c.baseline, 1)) in self._unseen for c in word):
            return False
        box = pymupdf.Rect(union([char.box for char in word])) * self._place
        rows = slice(max(0, int(box.y0)), max(0, int(box.y1) + 1))
        shades = self._shades[rows, max(0, int(box.x0)) : max(0, int(box.x1) + 1)]
        return shades.size > 0 and int(shades.max()) - int(shades.min()) >= _LEAST_CONTRAST


def _printed(chars: list[Char], ink: _Ink) -> list[Char]:
    kept: list[Char] = []
    for is_blank, group in groupby(chars, key=lambda char: not char.text.strip()):
        word = list(group)
        if is_blank or ink.shows(word):
            kept += word
    return kept


def read_lines(page: pymupdf.Page) -> list[list[Char]]:
    """Printed characters, grouped as the PDF writes them.

    Rotated text is left out, and so is the text that nobody can see.
    """
    ink = _Ink(page)
    flags = pymupdf.TEXTFLAGS_TEXT | pymupdf.TEXT_PRESERVE_LIGATURES
    links = [tuple(link["from"]) for link in page.get_links()]
    lines: list[list[Char]] = []
    index = 0
    number = 0
    for block_number, block in enumerate(page.get_text("rawdict", flags=flags)["blocks"]):
        for line in block.get("lines", []):
            horizontal = abs(line["dir"][1]) < 0.01 and line["dir"][0] > 0
            chars: list[Char] = []
            for span in line["spans"]:
                bold = (
                    bool(span["flags"] & pymupdf.TEXT_FONT_BOLD) or "bold" in span["font"].lower()
                )
                for item in span["chars"]:
                    x0, y0, x1, y1 = item["bbox"]
                    x, y = (x0 + x1) / 2, (y0 + y1) / 2
                    char = Char(
                        text=item["c"],
                        index=index,
                        line=number,
                        block=block_number,
                        box=(x0, y0, x1, y1),
                        baseline=item["origin"][1],
                        size=span["size"],
                        bold=bold,
                        linked=any(a <= x <= c and b <= y <= d for a, b, c, d in links),
                    )
                    index += 1
                    chars.append(char)
            number += 1
            if horizontal:
                chars = _printed(chars, ink)
                if any(char.text.strip() for char in chars):
                    lines.append(chars)
    return lines


def raw_text(chars: Sequence[Char]) -> str:
    """Text as extracted. A change of line becomes a line break."""
    text = ""
    line = chars[0].line if chars else 0
    for char in chars:
        if char.line != line:
            text += "\n"
            line = char.line
        text += char.text
    return text


def normalize(text: str) -> str:
    """For comparison only (ADR 0001). Digits, signs and units are never changed."""
    text = unicodedata.normalize("NFC", text)
    for ligature, letters in LIGATURES.items():
        text = text.replace(ligature, letters)
    text = re.sub(r"(?<=[^\W\d_])[-\u00ad]\s*\n\s*(?=[^\W\d_])", "", text)
    return " ".join(text.split())


def restore(chars: Sequence[Char]) -> tuple[str, list[Number]]:
    """Text shown to the reader, on one line, and its numbers with their characters."""
    marks = _scripts(chars)
    text = ""
    owners: list[Char | None] = []  # character behind each letter of the text

    def write(letters: str, char: Char | None) -> None:
        nonlocal text
        text += letters
        owners.extend([char] * len(letters))

    line = chars[0].line if chars else 0
    for position, char in enumerate(chars):
        if char.line != line:
            line = char.line
            is_word_cut = text.endswith(("-", "\u00ad")) and text[-2:-1].isalpha()
            if is_word_cut and char.text.isalpha() and char.text.islower():
                text = text[:-1]
                owners.pop()
            elif not text.endswith(" "):
                write(" ", None)
        if not char.text.strip():
            if text and not text.endswith(" "):
                write(" ", None)
            continue
        if position in marks.powers:
            write("^", None)
        letters = unicodedata.normalize("NFC", char.text)
        write("".join(LIGATURES.get(letter, letter) for letter in letters), char)
    kept = len(text.rstrip())
    text, owners = text[:kept], owners[:kept]
    return text, _numbers(text, owners, marks.doubtful)


@dataclass
class _Marks:
    powers: set[int] = field(default_factory=set)  # rank of the first character of an exponent
    doubtful: set[int] = field(default_factory=set)  # `Char.index` of unexplained small characters


def _scripts(chars: Sequence[Char]) -> _Marks:
    """Tell exponents from the small characters whose role is not established."""
    marks = _Marks()
    printed = [(i, char) for i, char in enumerate(chars) if char.text.strip()]
    if not printed:
        return marks
    main = main_size([char for _, char in printed])
    base: Char | None = None
    script: list[tuple[int, Char]] = []
    before = ""  # printed full-size text on the left, spaces included

    def close() -> None:
        nonlocal script
        if not script:
            return
        if base is not None and _is_power(before, base, [char for _, char in script]):
            marks.powers.add(script[0][0])
        else:
            marks.doubtful.update(char.index for _, char in script)
        script = []

    for i, char in enumerate(chars):
        if not char.text.strip():
            close()
            before += " "
            continue
        if char.size < SMALL * (base.size if base else main):
            script.append((i, char))
        else:
            close()
            before += char.text
            base = char
    close()
    return marks


def _is_power(before: str, base: Char, script: list[Char]) -> bool:
    """Only a power of ten is certain: « × 10^18 » or « 10^-9 ».

    A call to a note glued to a number looks the same after « = », so « 6^3 » stays doubtful.
    """
    exponent = "".join(char.text for char in script)
    match = re.search(r"(?P<sign>[×·⋅]?)\s*(?<![\d.,])10$", before)
    signed = exponent[:1] in tuple(MINUS)
    return (
        match is not None
        and re.fullmatch(rf"[{MINUS}]?\d{{1,3}}", exponent) is not None
        and (bool(match["sign"]) or signed)
        and not any(char.linked for char in script)
        and all(char.baseline < base.baseline - 0.15 * base.size for char in script)
        and script[0].box[0] - base.box[2] < 0.25 * base.size
    )


# A number that is not a piece of a word, such as « P100 ». A unit may follow it.
_NUMBER = re.compile(
    rf"(?<![\w.])(?:(?<!\d)[+{MINUS}])?\d+(?:,\d{{3}})*(?:\.\d+)?"
    rf"(?:\s?[×·⋅]\s?10\^[{MINUS}]?\d+)?(?:\^[{MINUS}]?\d+)?(?:\s?%)?"
)


def _numbers(text: str, owners: list[Char | None], doubtful: set[int]) -> list[Number]:
    numbers = []
    for match in _NUMBER.finditer(text):
        start, end = match.span()
        # « 28.4a » or « 3D »: glued letters are part of the reading, unless they are small.
        after = end
        while after < len(text) and (owner := owners[after]) and owner.index in doubtful:
            after += 1
        inside = [
            i for i in range(start, after) if (owner := owners[i]) and owner.index in doubtful
        ]
        if (
            not inside
            and after < len(text)
            and text[after].isalpha()
            and text[after] not in "kKMBx"
        ):
            continue
        found = [owner for owner in owners[start:after] if owner is not None]
        readings = []
        if inside:
            readings = [text[start : inside[0]].strip(), text[start:after].strip()]
        numbers.append(
            Number(text[start:after], start, after, found, bool(inside), [r for r in readings if r])
        )
    return numbers
