"""Tables drawn with horizontal rules.

A cell is trusted only when its row, its column and its group of columns are found without any
doubt (ADR 0001). Otherwise the structure is ambiguous, and no figure is checked against it.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

import pymupdf

from aplomb.pdf.text import SMALL, Box, Char, Number, main_size, overlap, restore, union, zone


@dataclass
class Segment:
    """Characters of one line of the table, without any wide gap."""

    chars: list[Char]
    text: str
    numbers: list[Number]
    box: Box


@dataclass
class Column:
    name: str
    group: str | None
    box: Box


@dataclass
class Cell:
    column: int
    segment: Segment
    problem: str = ""  # the structure is ambiguous
    touches_rule: bool = False  # the structure is known, the highlight is not reliable


@dataclass
class Row:
    label: str
    cells: list[Cell]
    problem: str = ""


@dataclass
class Table:
    box: Box
    stub: str = ""
    columns: list[Column] = field(default_factory=list)
    rows: list[Row] = field(default_factory=list)
    problem: str = ""
    words: str = ""  # what is printed in a table that is not understood, line by line


class AmbiguousError(Exception):
    """The structure of the table could not be established."""


def find_rules(page: pymupdf.Page) -> list[Box]:
    """Horizontal rules, whether drawn as lines or as thin rectangles."""
    rules = []
    for drawing in page.get_drawings():
        for item in drawing["items"]:
            if item[0] == "l":
                half = (drawing["width"] or 0) / 2
                (ax, ay), (bx, by) = item[1], item[2]
                box = (min(ax, bx), min(ay, by) - half, max(ax, bx), max(ay, by) + half)
            elif item[0] == "re":
                box = tuple(item[1])
            else:
                continue
            if box[3] - box[1] < 2 and box[2] - box[0] > 10:
                rules.append(box)
    return sorted(set(rules), key=lambda rule: (rule[1], rule[0]))


def _same_width(a: Box, b: Box) -> bool:
    return abs(a[0] - b[0]) < 1 and abs(a[2] - b[2]) < 1


def _merge_pieces(rules: list[Box]) -> list[Box]:
    """Some tables draw a rule cell by cell. Join the pieces that touch."""
    merged: list[Box] = []
    for rule in rules:
        last = merged[-1] if merged else None
        if last and abs(last[1] - rule[1]) < 0.6 and -1 < rule[0] - last[2] < 1:
            merged[-1] = union([last, rule])
        else:
            merged.append(rule)
    return merged


def find_frames(page: pymupdf.Page, captions: list[Box]) -> list[tuple[Box, list[Box]]]:
    """Areas closed by at least three rules of the same width, with every rule inside.

    A caption between two rules separates two tables.
    """
    rules = _merge_pieces(find_rules(page))
    frames = []
    used: set[int] = set()
    for i, top in enumerate(rules):
        if i in used:
            continue
        stack = [i]
        for j in range(i + 1, len(rules)):
            if j in used or not _same_width(top, rules[j]):
                continue
            between = (top[0], rules[stack[-1]][1], top[2], rules[j][3])
            if any(between[1] < c[1] < between[3] and overlap(c, between) > 0 for c in captions):
                break
            stack.append(j)
        if len(stack) >= 3:
            used.update(stack)
            box = union([rules[j] for j in stack])
            inside = [r for r in rules if box[1] <= r[1] and r[3] <= box[3] and overlap(r, box) > 0]
            frames.append((box, inside))
    return frames


def is_tabular_beside(caption: Box, above: bool, rules: list[Box], chars: list[Char]) -> bool:
    """Is the line right above, or right below, a caption cut in columns?"""

    def gap(top: float, bottom: float) -> float:
        return caption[1] - bottom if above else top - caption[3]

    left, right = caption[0], caption[2]
    for rule in rules:
        if 0 < gap(rule[1], rule[3]) < 250 and overlap(rule, caption) > 0:
            left, right = min(left, rule[0]), max(right, rule[2])
    near = [
        char
        for char in chars
        if char.text.strip()
        and -1 < gap(char.box[1], char.box[3]) < 3 * char.size
        and left - 1 < char.box[0]
        and char.box[2] < right + 1
    ]
    if not near:
        return False
    closest = min(near, key=lambda char: gap(char.box[1], char.box[3])).baseline
    size = main_size(near)
    line = sorted(
        (
            c
            for c in near
            if abs(c.baseline - closest) < (0.6 * size if c.size < SMALL * size else 1)
        ),
        key=lambda c: c.box[0],
    )
    gaps = [b.box[0] - a.box[2] for a, b in zip(line, line[1:], strict=False)]
    wide = [g for g in gaps if g > size]
    # « 7  Conclusion » has one gap of about one em too, but it is in bold and has no rule.
    if len(wide) == 1 and all(char.bold for char in line):
        before = "".join(char.text for char in line[: gaps.index(wide[0]) + 1])
        if re.fullmatch(r"(?:[A-Z]|\d+)(?:\.\d+)*\.?", before):
            return False
    has_rule = any(0 < gap(r[1], r[3]) < 250 and overlap(r, caption) > 0 for r in rules)
    return len(wide) > 1 or any(has_rule or g > 2.2 * size for g in wide)


def find_open_frame(
    rules: list[Box], caption: Box, chars: list[Char]
) -> tuple[Box, list[Box]] | None:
    """A table with a rule under its header, but none above or below.

    It starts right under its caption. Every line must fit in the width of the rule and be cut in
    columns, down to a clear gap. Anything else is left ambiguous.
    """
    under = [
        r
        for r in _merge_pieces(rules)
        if 0 < r[1] - caption[3] < 60 and r[2] - r[0] > 80 and overlap(r, caption) > 0
    ]
    if not under:
        return None
    left, top, right, _ = under[0]
    near = [
        char
        for char in chars
        if char.text.strip()
        and char.baseline > caption[3] + 1
        and left - 15 < char.box[0]
        and char.box[2] < right + 15
    ]
    if not near:
        return None
    stream = {char.index: char for char in chars}
    size = main_size(near)
    baselines = sorted({char.baseline for char in near if char.size >= SMALL * size})
    for last, following in zip(baselines, baselines[1:], strict=False):
        if last > top and following - last > 2.2 * size:
            near = [char for char in near if char.baseline < last + size]
            break
    kept: list[list[Char]] = []
    try:
        for line in _split_lines(near):
            fits = all(left - 1 < c.box[0] and c.box[2] < right + 1 for c in line)
            if not fits or len(_split_segments(line, stream)) < 2:
                return None
            kept.append(line)
    except AmbiguousError:
        return None
    if not kept or not kept[0][0].baseline < top < kept[-1][0].baseline:
        return None
    box = (left, caption[3], right, zone(kept[-1])[3] + 2)
    edges = [(left, box[1], right, box[1]), (left, box[3], right, box[3])]
    inside = [r for r in rules if box[1] < r[1] < box[3] and overlap(r, box) > 0]
    return box, sorted([*edges, *inside], key=lambda rule: (rule[1], rule[0]))


def _split_lines(chars: list[Char]) -> list[list[Char]]:
    """Group characters by baseline. Each script character joins the character it follows."""
    size = main_size(chars)
    lines: list[list[Char]] = []
    scripts = []
    for char in sorted(chars, key=lambda char: char.baseline):
        if char.size < SMALL * size:
            scripts.append(char)
        elif lines and char.baseline - lines[-1][-1].baseline < 1:
            lines[-1].append(char)
        else:
            lines.append([char])
    for script in sorted(scripts, key=lambda char: char.box[0]):
        hosts = [
            line
            for line in lines
            if any(
                abs(char.box[2] - script.box[0]) < 0.25 * size
                and abs(char.baseline - script.baseline) < 0.6 * size
                for char in line
            )
        ]
        if len(hosts) != 1:
            raise AmbiguousError(f"Le petit caractère « {script.text} » n’a pas de ligne certaine")
        hosts[0].append(script)
    return [sorted(line, key=lambda char: char.box[0]) for line in lines]


def _split_segments(line: list[Char], stream: dict[int, Char]) -> list[Segment]:
    """Cut a line at gaps wider than one em. The text follows the extraction order."""
    size = max(char.size for char in line)
    groups = [[line[0]]]
    right = line[0].box[2]
    for char in line[1:]:
        if char.box[0] - right > size:
            groups.append([])
        groups[-1].append(char)
        right = max(right, char.box[2])
    segments = []
    for group in groups:
        first, last = min(c.index for c in group), max(c.index for c in group)
        extract = [stream[i] for i in range(first, last + 1) if i in stream]
        if [c.index for c in group] != [c.index for c in extract if c.text.strip()]:
            raise AmbiguousError("Le PDF n’écrit pas ce tableau dans l’ordre affiché")
        text, numbers = restore(extract)
        segments.append(Segment(group, text, numbers, zone(group)))
    return segments


def read_table(box: Box, rules: list[Box], chars: list[Char]) -> Table:
    """Read the characters of the page that lie between the rules of one table."""
    stream = {char.index: char for char in chars}
    printed = [char for char in chars if char.text.strip()]
    table = Table(box)
    try:
        _read(table, rules, printed, stream)
    except AmbiguousError as error:
        table.problem = str(error)
        table.columns, table.rows = [], []
        table.words = _words(box, printed)
    return table


def _words(box: Box, printed: list[Char]) -> str:
    """The printed text, without any claim on its rows or on its columns."""
    lines: dict[int, list[Char]] = {}
    for char in printed:
        x, y = (char.box[0] + char.box[2]) / 2, (char.box[1] + char.box[3]) / 2
        if box[0] <= x <= box[2] and box[1] <= y <= box[3]:
            lines.setdefault(round(char.baseline), []).append(char)
    text = ""
    for _, line in sorted(lines.items()):
        right = None
        for char in sorted(line, key=lambda char: char.box[0]):
            if right is not None and char.box[0] - right > 0.15 * char.size:
                text += " "
            text += char.text
            right = char.box[2]
        text += "\n"
    return text.strip()


def _read(table: Table, rules: list[Box], printed: list[Char], stream: dict[int, Char]) -> None:
    box = table.box
    full = [rule for rule in rules if _same_width(rule, box)]
    top, middle, bottom = full[0], full[1], full[-1]
    partial = [rule for rule in rules if top[1] < rule[1] < middle[1] and rule not in full]

    inside = [c for c in printed if box[0] - 1 < c.box[0] and c.box[2] < box[2] + 1]
    header = [c for c in inside if top[3] < c.baseline < middle[1] + 1]
    body = [c for c in inside if middle[3] < c.baseline < bottom[1] + 1]
    if not header or not body:
        raise AmbiguousError("L’en-tête ou le corps du tableau est vide")

    columns, groups = _read_header(header, partial, stream)
    names = [Column(leaf.text, group.text if group else None, leaf.box) for leaf, group in columns]
    unsure = [
        name
        for name, titles in zip(names, columns, strict=True)
        if any(number.doubtful for title in titles if title for number in title.numbers)
    ]
    cut = [(line, _split_segments(line, stream)) for line in _split_lines(body)]
    # Nothing is written above the row labels: the first name is the one of a column of values.
    labels = [s for _, segments in cut for s in segments if s.box[2] <= names[0].box[0]]
    labels = [s for s in labels if not any(overlap(s.box, name.box) > 0 for name in names)]
    if labels:
        names.insert(0, Column("", None, union([label.box for label in labels])))
    table.stub, table.columns = names[0].name, names[1:]

    lines = []
    for line, segments in cut:
        section = sum(1 for rule in full[1:] if rule[1] < line[0].baseline)
        lines.append((section, segments, _place(segments, names)))
    _check_header_is_whole(lines)

    extents = [column.box for column in names]
    for _, _, (cells, _) in lines:
        for i, segment in cells.items():
            extents[i] = union([extents[i], segment[0].box])
    if any(overlap(a, b) > 0 for i, a in enumerate(extents) for b in extents[i + 1 :]):
        raise AmbiguousError("Des colonnes du tableau se chevauchent")

    table.rows = [_row(cells, spans, rules) for _, _, (cells, spans) in lines]
    for row in table.rows:
        for cell in row.cells:
            if cell.column >= 0 and any(table.columns[cell.column] is name for name in unsure):
                cell.problem = cell.problem or (
                    "L’intitulé de cette colonne contient un petit caractère non expliqué"
                )
    _check_rows(table.rows, len(table.columns), [section for section, _, _ in lines])


def _read_header(
    header: list[Char], partial: list[Box], stream: dict[int, Char]
) -> tuple[list[tuple[Segment, Segment | None]], list[Segment]]:
    """Column names from left to right, each with the title of its group."""
    titles = [part for line in _split_lines(header) for part in _split_segments(line, stream)]

    def rule_below(title: Segment) -> Box | None:
        middle = (title.box[0] + title.box[2]) / 2
        below = [r for r in partial if r[1] > title.chars[0].baseline and r[0] < middle < r[2]]
        return min(below, key=lambda r: r[1]) if below else None

    groups = [(title, rule) for title in titles if (rule := rule_below(title)) is not None]
    leaves = sorted((t for t in titles if rule_below(t) is None), key=lambda t: t.box[0])
    if len(leaves) < 2:
        raise AmbiguousError("Les colonnes du tableau ne sont pas reconnues")
    if any(overlap(a.box, b.box) > 0 for a, b in zip(leaves, leaves[1:], strict=False)):
        raise AmbiguousError("Des intitulés de colonne sont superposés")
    columns: list[tuple[Segment, Segment | None]] = []
    for leaf in leaves:
        above = [
            title
            for title, rule in groups
            if rule[0] - 1 <= leaf.box[0] and leaf.box[2] <= rule[2] + 1
        ]
        if len(above) > 1 or (not above and any(overlap(leaf.box, r) > 0 for r in partial)):
            raise AmbiguousError(f"Le groupe de la colonne « {leaf.text} » n’est pas certain")
        columns.append((leaf, above[0] if above else None))
    # A title set apart on its own line, without a rule under it, would become a column.
    baselines = {round(leaf.chars[0].baseline) for leaf, _ in columns[1:]}
    if max(baselines) - min(baselines) > 2:
        raise AmbiguousError("Les intitulés de colonne ne sont pas alignés")
    return columns, [title for title, _ in groups]


Placed = tuple[dict[int, list[Segment]], list[tuple[list[int], Segment]]]


def _place(segments: list[Segment], columns: list[Column]) -> Placed:
    """Put each segment under the only column name it overlaps."""
    cells: dict[int, list[Segment]] = {}
    spans = []
    for segment in segments:
        under = [i for i, column in enumerate(columns) if overlap(segment.box, column.box) > 0]
        if len(under) == 1:
            cells.setdefault(under[0], []).append(segment)
        else:
            spans.append((under, segment))
    return cells, spans


def _check_header_is_whole(lines: list[tuple[int, list[Segment], Placed]]) -> None:
    """A full-width rule inside the header would turn its lower half into data."""
    sections = sorted({section for section, _, _ in lines})
    first = [(cells, spans) for section, _, (cells, spans) in lines if section == sections[0]]
    has_values = any(
        segment.numbers
        for cells, _ in first
        for i, found in cells.items()
        if i
        for segment in found
    )
    if len(sections) > 1 and not has_values:
        raise AmbiguousError("L’en-tête du tableau est peut-être coupé par un filet")
    if 0 not in first[0][0]:
        raise AmbiguousError("La première ligne du tableau n’a pas d’intitulé")


def _row(cells: dict[int, list[Segment]], spans: list, rules: list[Box]) -> Row:
    label = cells.get(0, [])
    row = Row(label[0].text if len(label) == 1 else "", [])
    if len(label) != 1:
        row.problem = "Cette ligne n’a pas un intitulé unique"
    elif any(number.doubtful for number in label[0].numbers):
        row.problem = "L’intitulé de cette ligne contient un petit caractère non expliqué"
    for i, found in sorted(cells.items()):
        if i == 0:
            continue
        for segment in found:
            cell = Cell(i - 1, segment)
            if len(found) > 1:
                cell.problem = "Plusieurs valeurs dans la même case"
            box = segment.box
            cell.touches_rule = any(
                overlap(box, rule) > 0 and rule[1] < box[3] and rule[3] > box[1] for rule in rules
            )
            row.cells.append(cell)
    for under, segment in spans:
        problem = "Cette valeur est à cheval sur plusieurs colonnes"
        if not under:
            problem = "Cette valeur n’est sous aucun intitulé de colonne"
            row.problem = row.problem or problem
        elif under[0] == 0:
            row.problem = row.problem or "L’intitulé de cette ligne déborde sur les colonnes"
        row.cells.append(Cell(max(under[0] - 1, 0) if under else -1, segment, problem))
    return row


def _check_rows(rows: list[Row], width: int, sections: list[int]) -> None:
    """Flag the rows that may be one row cut in two, or two rows with the same name."""
    names = Counter(row.label for row in rows if row.label)
    for row in rows:
        if names[row.label] > 1 and row.label:
            row.problem = row.problem or "Deux lignes portent le même intitulé"

    def filled(row: Row) -> set[int]:
        return {cell.column for cell in row.cells}

    cut = "Cette ligne est peut-être coupée en deux"
    incomplete = [not row.label or not row.cells for row in rows]
    for i, row in enumerate(rows):
        for j in (i - 1, i + 1):
            if not 0 <= j < len(rows) or sections[i] != sections[j]:
                continue
            a, b = filled(row), filled(rows[j])
            halves = bool(a and b) and not a & b and a | b == set(range(width))
            if incomplete[j] or halves:
                row.problem = row.problem or cut
