"""Cut an article into passages, each with its section, its page and its place on the page.

A passage is a paragraph, a caption or a table. It never crosses a page. Its place comes from the
extraction, never from a later search, because the same words can appear several times.
"""

from __future__ import annotations

import re
from collections import Counter
from collections.abc import Callable, Iterator
from dataclasses import dataclass, field

import pymupdf

from aplomb.pdf.references import reference_places
from aplomb.pdf.tables import (
    Table,
    find_frames,
    find_open_frame,
    find_rules,
    is_tabular_beside,
    read_table,
)
from aplomb.pdf.text import (
    SMALL,
    Box,
    Char,
    Number,
    main_size,
    normalize,
    overlap,
    raw_text,
    read_lines,
    restore,
    union,
    zone,
)

# About 300 tokens: below the 512 tokens of the encoder, prefix included. Checked when indexing.
MAX_CHARS = 1100
_LABEL = r"(?:Table|TABLE|Figure|FIGURE|Fig\.|FIG\.)\s+(?:[A-Z]?[\d.]*\d|[IVX]+)"
_CAPTION = re.compile(rf"{_LABEL}\s*[:.|]\s+\S")
_BOLD_CAPTION = re.compile(rf"{_LABEL}\s")
_NUMBERED = re.compile(
    r"(?:\d{1,2}(?:\.\d{1,2}){0,3}|[A-Z](?:\.\d{1,2}){1,3}|[A-Z]|[IVX]{1,4})\.?\s+\S"
)
_KNOWN = re.compile(
    r"(?:\d{1,2}\.?\s+|[IVX]+\.\s+)?(?:abstract|introduction|related works?|background|conclusions?"
    r"|discussion|limitations?|references|bibliography|acknowledge?ments?|appendix|appendices)\b.*",
    re.I,
)
_NAMES = (
    "abstract|introduction|related works?|background|conclusions?|discussion|limitations?"
    "|references|bibliography|acknowledge?ments?"
)
_ALONE = re.compile(rf"(?:\d{{1,2}}\.?\s+|[IVX]+\.\s+)?(?P<name>{_NAMES}):?", re.I)


@dataclass
class Passage:
    page: int
    section: str | None
    kind: str  # paragraph, caption, table or reference
    raw: str
    text: str
    rects: list[Box]
    numbers: list[Number]
    problem: str = ""  # why the place on the page is not certain
    table: Table | None = None
    transform: pymupdf.Matrix | None = None
    above: list[str] = field(default_factory=list)  # titles just before, without text of their own

    def as_dict(self) -> dict:
        """What is stored. Places are given in the coordinates of the PDF itself."""
        place = self._place
        return {
            "page": self.page,
            "section": self.section,
            "above": self.above,
            "kind": self.kind,
            "raw": self.raw,
            "text": self.text,
            "rects": [place(rect) for rect in self.rects],
            "problem": self.problem,
            "numbers": [
                {
                    "text": number.text,
                    "start": number.start,
                    "end": number.end,
                    "rects": [place(rect) for rect in _rects(number.chars)],
                    "doubtful": number.doubtful,
                    "readings": number.readings,
                }
                for number in self.numbers
            ],
            "table": self._table() if self.table else None,
        }

    def _place(self, rect: Box) -> list[float]:
        box = pymupdf.Rect(rect) * self.transform if self.transform else pymupdf.Rect(rect)
        box.normalize()
        return [round(value, 2) for value in box]

    def _table(self) -> dict:
        table = self.table
        return {
            "problem": table.problem,
            "words": table.words,
            "rect": self._place(table.box),
            "stub": table.stub,
            "columns": [
                {"name": c.name, "group": c.group, "rect": self._place(c.box)}
                for c in table.columns
            ],
            "rows": [
                {
                    "label": row.label,
                    "problem": row.problem,
                    "cells": [
                        {
                            "column": cell.column,
                            "text": cell.segment.text,
                            "rect": self._place(cell.segment.box),
                            "problem": cell.problem,
                            "touches_rule": cell.touches_rule,
                            "doubtful": any(n.doubtful for n in cell.segment.numbers),
                            "numbers": [
                                {
                                    "text": n.text,
                                    "rects": [self._place(r) for r in _rects(n.chars)],
                                    "doubtful": n.doubtful,
                                    "readings": n.readings,
                                }
                                for n in cell.segment.numbers
                            ],
                        }
                        for cell in row.cells
                    ],
                }
                for row in table.rows
            ],
        }


@dataclass
class _Line:
    """What the eye sees as one line, even when the PDF writes it in several pieces."""

    chars: list[Char]
    box: Box = field(init=False)
    size: float = field(init=False)

    def __post_init__(self) -> None:
        printed = [char for char in self.chars if char.text.strip()]
        self.size = main_size(printed)
        full = [char for char in printed if char.size >= SMALL * self.size]
        # A page number or a mark in the margin aside, the height is the one of the main text.
        self.box = (
            min(char.box[0] for char in printed),
            zone(full)[1],
            max(char.box[2] for char in printed),
            zone(full)[3],
        )

    @property
    def text(self) -> str:
        return " ".join(raw_text(self.chars).split())

    @property
    def bold(self) -> bool:
        letters = [char for char in self.chars if char.text.isalpha()]
        return bool(letters) and sum(char.bold for char in letters) > 0.8 * len(letters)


def _visual_lines(lines: list[list[Char]]) -> list[_Line]:
    """Join the pieces of a line that follow each other in the PDF and share the same height."""
    result: list[_Line] = []
    for chars in lines:
        line = _Line(chars)
        if result and _continues(result[-1], line):
            result[-1] = _Line(result[-1].chars + chars)
        else:
            result.append(line)
    return result


def _continues(last: _Line, line: _Line) -> bool:
    """MuPDF starts a new line, and often a new block, around a fraction such as « 1/√dk ».

    The lower part of a fraction, or an index under an exponent, starts under small characters:
    a piece follows the line when it starts after its last character of the usual size.
    """
    printed = [char for char in last.chars if char.text.strip()]
    end = max(char.box[2] for char in printed if char.size >= SMALL * last.size)
    if line.box[0] < end - 0.5 * last.size:
        return False
    shared = min(line.box[3], last.box[3]) - max(line.box[1], last.box[1])
    height = min(line.box[3] - line.box[1], last.box[3] - last.box[1])
    is_level = shared > 0.4 * height
    if line.chars[0].block == last.chars[0].block and is_level:
        return True
    is_short = line.box[2] - line.box[0] < 3 * last.size
    is_near = line.box[0] - last.box[2] < last.size
    return is_near and (is_level or (is_short and shared > 0))


@dataclass
class _Page:
    number: int
    lines: list[_Line]
    chars: list[Char]
    tables: list[Table]
    rules: list[Box]
    height: float
    transform: pymupdf.Matrix
    claimed: list[Box] = field(default_factory=list)  # tables already given to a caption


def _is_caption(line: _Line) -> bool:
    """« Table 1 compares… » opens a sentence, unless its label is in bold."""
    text = line.text + " "
    if _CAPTION.match(text):
        return True
    label = _BOLD_CAPTION.match(text)
    printed = [char for char in line.chars if char.text.strip()]
    length = len(re.sub(r"\s", "", label[0])) if label else 0
    return length > 0 and all(char.bold for char in printed[:length])


def _read_page(page: pymupdf.Page) -> _Page:
    pieces = read_lines(page)
    chars = [char for line in pieces for char in line]
    lines = _visual_lines(pieces)
    captions = [line for line in lines if _is_caption(line)]
    rules = find_rules(page)
    height = page.rect.height
    heads = [_under(rule) for rule in rules if _is_under_a_head(rule, lines, height)]
    frames = find_frames(page, [line.box for line in captions] + heads)
    # Without a caption beside it, a frame may be an algorithm: its text must not disappear.
    names = [line.box for line in captions if _names_a_table(line.text)]
    frames = [frame for frame in frames if any(_is_beside(frame[0], name) for name in names)]
    return _Page(
        number=page.number + 1,
        lines=lines,
        chars=chars,
        tables=[read_table(box, inside, chars) for box, inside in frames],
        rules=rules,
        height=height,
        transform=~page.transformation_matrix,
    )


def _names_a_table(text: str) -> bool:
    return re.match("table", text, re.I) is not None


def _is_beside(table: Box, caption: Box) -> bool:
    """A caption may have several lines: its first one can be far above the table."""
    is_close = caption[1] - table[3] < 40 and table[1] - caption[3] < 120
    return is_close and overlap(table, caption) > 0


def _is_under_a_head(rule: Box, lines: list[_Line], height: float) -> bool:
    """The rule printed under a running head never belongs to a table."""
    return any(
        line.box[3] < 0.1 * height and 0 <= rule[1] - line.box[3] < 8 and not _is_caption(line)
        for line in lines
    )


def _under(rule: Box) -> Box:
    return (rule[0], rule[1] + 0.1, rule[2], rule[3] + 0.2)


def _running_titles(pages: list[_Page]) -> set[str]:
    """Texts repeated at the top or at the bottom of several pages, digits aside."""
    seen: Counter[str] = Counter()
    for page in pages:
        seen.update({_mark(line) for line in page.lines if _in_margin(line, page)})
    return {mark for mark, count in seen.items() if count >= max(3, len(pages) // 4)}


def _mark(line: _Line) -> str:
    return re.sub(r"\d+", "#", line.text)


def _in_margin(line: _Line, page: _Page) -> bool:
    return line.box[3] < 0.1 * page.height or line.box[1] > 0.9 * page.height


def _within(line: _Line, box: Box) -> bool:
    middle = (line.box[1] + line.box[3]) / 2
    return box[1] - 1 < middle < box[3] + 1 and overlap(line.box, box) > 0


def _paragraphs(lines: list[_Line]) -> Iterator[list[_Line]]:
    """Follow the reading order of the PDF and cut where the layout starts a new paragraph."""
    current: list[_Line] = []
    left = right = 0.0
    for line in lines:
        if current:
            last = current[-1]
            pitch = line.box[1] - last.box[1]
            same_column = overlap(line.box, (left, 0, right, 0)) > 0
            is_near = 0 < pitch < 1.75 * max(last.size, line.size)
            # Two lines printed one over the other, and not two pieces of the same line.
            is_over = abs(pitch) < 0.5 * line.size and overlap(last.box, line.box) > 5 * line.size
            is_indented = (
                line.box[0] > left + 0.8 * line.size and line.box[0] < left + 4 * line.size
            )
            is_first_indent = len(current) == 1 and current[0].box[0] > line.box[0]
            is_short = last.box[2] < right - 2 * line.size
            starts = (
                not same_column
                or not is_near
                or is_over
                or abs(line.size - main_size_of(current)) > 0.6
                or _is_caption(line)
                or (_is_alone(line) and _ends(last))
                or (_is_alone(last) and len(current) == 1)
                or (is_indented and not is_first_indent and (is_short or _ends(last)))
                or (is_short and _ends(last) and len(current) > 1)
            )
            if starts:
                yield current
                current = []
        if not current:
            left, right = line.box[0], line.box[2]
        current.append(line)
        left, right = min(left, line.box[0]), max(right, line.box[2])
    if current:
        yield current


def _is_alone(line: _Line) -> bool:
    """« 1. Introduction », even when its paragraph is printed right below in the same size."""
    title = _ALONE.fullmatch(line.text.strip())
    return title is not None and title["name"][0].isupper()


def main_size_of(lines: list[_Line]) -> float:
    return Counter(round(line.size, 1) for line in lines).most_common(1)[0][0]


def _ends(line: _Line) -> bool:
    return line.text.rstrip()[-1:] in tuple(".:?!")


def _is_heading(lines: list[_Line], body: float, titles: set[str]) -> bool:
    text = " ".join(line.text for line in lines)
    if len(lines) > 2 or len(text) > 120 or not any(char.isalpha() for char in text):
        return False
    stands_out = all(line.bold for line in lines) or min(line.size for line in lines) > 1.1 * body
    small_capitals = text.isupper() and len(text) > 3
    if _KNOWN.fullmatch(text) and len(text) < 60:
        return stands_out or small_capitals or len(lines) == 1 and len(text) < 25
    # « 2 ALGORITHM » or « III. DETECTORS », in the size and the weight of the text
    if small_capitals and "=" not in text and _NUMBERED.match(text):
        return re.search(r"[A-Z]{4}", text) is not None
    name = _title(text)
    if (stands_out or small_capitals) and name in titles:
        return True
    return stands_out and _NUMBERED.match(text) is not None and not text.endswith((".", ","))


def _title(text: str) -> str:
    """Name of a section without its number, to compare with the outline of the PDF."""
    text = re.sub(r"^(?:[\dA-Z]{1,2}(?:\.\d+)*|[IVX]+)\.?\s+", "", normalize(text))
    return re.sub(r"\W+", "", text).lower()


def _is_prose(text: str) -> bool:
    """Leave out the labels of a figure, the pieces of a formula and isolated numbers."""
    return len(re.findall(r"[A-Za-z]{3,}", text)) >= 5 or len(re.findall(r"\b[a-z]{3,}", text)) >= 4


def _cut(chars: list[Char]) -> Iterator[list[Char]]:
    """Cut a long paragraph between two sentences, or between two words if there is no choice."""
    while len(chars) > MAX_CHARS:
        text = "".join(char.text if char.text.strip() else " " for char in chars[:MAX_CHARS])
        ends = [match.end() for match in re.finditer(r"[a-z)\]%\d][.?!]\s+(?=[A-Z\[(])", text)]
        ends = [end for end in ends if end > MAX_CHARS // 3]
        at = ends[-1] if ends else text.rfind(" ") + 1 or MAX_CHARS
        yield chars[:at]
        chars = chars[at:]
    if any(char.text.strip() for char in chars):
        yield chars


def _rects(chars: list[Char]) -> list[Box]:
    """One box per printed line. A line keeps the height of its main text."""
    groups: list[list[Char]] = []
    for char in chars:
        if not char.text.strip():
            continue
        last = groups[-1][-1] if groups else None
        if (
            last
            and abs(char.baseline - last.baseline) < 0.7 * max(char.size, last.size)
            and (char.box[0] > last.box[0] - 0.5 * last.size)
        ):
            groups[-1].append(char)
        else:
            groups.append([char])
    boxes = []
    for group in groups:
        size = main_size(group)
        full = [char for char in group if char.size >= SMALL * size]
        height = zone(full)
        whole = union([char.box for char in group])
        boxes.append((whole[0], height[1], whole[2], height[3]))
    return boxes


def _check_place(passage: Passage, chars: list[Char], page: _Page) -> None:
    """Read the zone again: it must hold the full-size characters of the passage and no other."""
    size = main_size([char for char in chars if char.text.strip()])

    def inside(char: Char) -> bool:
        x, y = char.middle, char.baseline - 0.25 * char.size
        return any(r[0] <= x <= r[2] and r[1] <= y <= r[3] for r in passage.rects)

    def readable(char: Char) -> bool:
        return bool(char.text.strip()) and char.size >= SMALL * size

    wanted = {char.index for char in chars if readable(char)}
    found = {char.index for char in page.chars if readable(char) and inside(char)}
    if wanted != found:
        passage.problem = "Le texte relu dans la zone n’est pas celui du passage"


def read_passages(
    pdf: pymupdf.Document, progress: Callable[[int, int], None] = lambda page, count: None
) -> list[Passage]:
    pages = []
    for page in pdf:
        pages.append(_read_page(page))
        progress(page.number + 1, pdf.page_count)
    sizes = Counter(
        round(line.size, 1) for page in pages for line in page.lines for _ in range(len(line.text))
    )
    if not sizes:
        return []
    body = sizes.most_common(1)[0][0]
    titles = {_title(title) for _, title, _ in pdf.get_toc()}
    running = _running_titles(pages)

    passages: list[Passage] = []
    section: str | None = None
    above: list[str] = []
    is_empty = False
    has_started = not any(
        re.fullmatch(r"abstract\W*", line.text, re.I) for page in pages[:2] for line in page.lines
    )
    for page in pages:
        # Whatever the titles look like, an article has begun by its third page.
        has_started = has_started or page.number > 2
        lines = [
            line
            for line in page.lines
            if not (_in_margin(line, page) and (_mark(line) in running or line.text.isdigit()))
        ]
        tables = list(page.tables)
        lines = [line for line in lines if not any(_within(line, t.box) for t in tables)]
        for group in _paragraphs(lines):
            if _is_heading(group, body, titles):
                above += [section] if section and is_empty else []
                is_empty = True
                section = " ".join(line.text for line in group)
                has_started = True
                continue
            if not has_started:
                continue  # title, authors and affiliations: they are on the identity sheet
            is_caption = _is_caption(group[0])
            kind = "caption" if is_caption else "paragraph"
            chars = [char for line in group for char in line.chars]
            if not is_caption and not _is_prose(raw_text(chars)):
                continue
            for part in _cut(chars):
                text, numbers = restore(part)
                passage = Passage(
                    page.number, section, kind, raw_text(part).strip(), text, _rects(part), numbers
                )
                passage.transform = page.transform
                passage.above, above, is_empty = above, [], False
                _check_place(passage, part, page)
                if kind == "caption" and _names_a_table(text):
                    passage.table = _claim(tables, group, page)
                    passage.kind = "table"
                passages.append(passage)
    for i in reference_places([vars(passage) for passage in passages]):
        passages[i].kind = "reference"
    return passages


def _claim(tables: list[Table], caption: list[_Line], page: _Page) -> Table:
    """The table right under or right above its caption. If there is one on each side, neither."""
    box = union([line.box for line in caption])
    side = [table for table in tables if overlap(table.box, box) > 0]
    above = [table for table in side if -2 < box[1] - table.box[3] < 40]
    below = [table for table in side if -2 < table.box[1] - box[3] < 40]
    free = [c for c in page.chars if not any(_holds(taken, c) for taken in page.claimed)]
    free_rules = [
        rule
        for rule in page.rules
        if not any(overlap(rule, t) > 0 and t[1] - 2 <= rule[1] <= t[3] + 2 for t in page.claimed)
    ]
    is_above = bool(above) or is_tabular_beside(box, True, page.rules, free)
    is_below = bool(below) or is_tabular_beside(box, False, page.rules, free)
    if is_above and is_below:
        return Table(box, problem="Cette légende est entre deux tableaux")
    if above or below:
        table = max(above, key=lambda t: t.box[3]) if above else min(below, key=lambda t: t.box[1])
        tables.remove(table)
    else:
        frame = find_open_frame(free_rules, box, page.chars) if is_below else None
        if not frame:
            return Table(box, problem="Les limites de ce tableau n’ont pas été trouvées")
        table = read_table(*frame, page.chars)
    page.claimed.append(table.box)
    return table


def _holds(box: Box, char: Char) -> bool:
    x, y = char.middle, char.baseline
    return box[0] - 1 <= x <= box[2] + 1 and box[1] <= y <= box[3]
