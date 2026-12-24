"""PROTOTYPE, throwaway (issue #10). Find table cells and exponents with PyMuPDF.

Nothing here knows the expected values. Whatever is not established is reported as uncertain.
"""

from __future__ import annotations

import re
from collections import Counter
from dataclasses import dataclass, field

import pymupdf

SMALL = 0.85  # a script character is smaller than this share of its neighbour
OPERATORS = "×·⋅="
DIGITS = re.compile(r"[0-9]+")
EXPONENT = re.compile(r"[-−]?[0-9]+")


@dataclass
class Char:
    text: str
    index: int  # rank in the extraction order of the page
    line: int
    box: pymupdf.Rect
    baseline: float
    size: float
    linked: bool

    @property
    def is_space(self) -> bool:
        return not self.text.strip()


@dataclass
class Segment:
    """Characters of one table line, without any wide gap."""

    chars: list[Char]
    raw_text: str = ""
    restored_text: str = ""
    problem: str = ""
    box: pymupdf.Rect = field(default_factory=pymupdf.Rect)


class UncertainError(Exception):
    """The structure of the table could not be established."""


def read_chars(page: pymupdf.Page) -> list[Char | None]:
    """Every character in extraction order. None marks the end of a line."""
    flags = pymupdf.TEXTFLAGS_TEXT | pymupdf.TEXT_PRESERVE_LIGATURES
    links = [link["from"] for link in page.get_links()]
    chars: list[Char | None] = []
    blocks = page.get_text("rawdict", flags=flags)["blocks"]
    for number, line in enumerate(line for block in blocks for line in block.get("lines", [])):
        for span in line["spans"]:
            for char in span["chars"]:
                box = pymupdf.Rect(char["bbox"])
                middle = (box.tl + box.br) / 2
                linked = any(middle in link for link in links)
                chars.append(
                    Char(
                        char["c"], len(chars), number, box, char["origin"][1], span["size"], linked
                    )
                )
        chars.append(None)
    return chars


def raw(chars: list[Char | None]) -> str:
    return "".join(char.text if char else "\n" for char in chars)


def union(chars: list[Char]) -> pymupdf.Rect:
    """Box of characters set on one line.

    Letters and digits alone give the height. Operators such as « · » come from a symbol font whose
    declared box reaches the next line, although the sign itself does not.
    """
    box = pymupdf.Rect()
    for char in chars:
        box |= char.box
    tall = [char.box for char in chars if char.text.isalnum()] or [box]
    box.y0, box.y1 = min(b.y0 for b in tall), max(b.y1 for b in tall)
    return box


def restore(chars: list[Char | None]) -> tuple[str, str]:
    """Restored text of a passage, and the reason why it is uncertain if there is one."""
    restored = ""
    base: Char | None = None  # last full-size character
    script: list[Char] = []
    problem = ""

    def flush() -> None:
        nonlocal restored, problem, script
        if not script:
            return
        text = "".join(char.text for char in script)
        number = re.search(r"([0-9.,]*[0-9])$", restored)
        before = restored[: number.start()].rstrip() if number else ""
        is_power = (
            number is not None
            and DIGITS.fullmatch(number[1]) is not None
            and before[-1:] in tuple(OPERATORS)
            and EXPONENT.fullmatch(text) is not None
            and not any(char.linked for char in script)
            and all(
                base is not None and char.baseline < base.baseline - 0.15 * base.size
                for char in script
            )
            and script[0].box.x0 - base.box.x1 < 0.25 * base.size
        )
        if is_power:
            restored += f"^{text}"
        else:
            restored += text
            problem = problem or f"Petit caractère « {text} » : exposant, indice ou appel de note ?"
        script = []

    # A passage can start with small characters: compare with the most common size, not the first.
    sizes = Counter(round(char.size, 2) for char in chars if char and not char.is_space)
    main_size = max(sizes, key=lambda size: (sizes[size], size))
    for char in chars:
        if char is None or char.is_space:
            flush()
            restored += char.text if char else "\n"
            continue
        reference = base.size if base else main_size
        if char.size < SMALL * reference:
            script.append(char)
        else:
            flush()
            restored += char.text
            base = char
    flush()
    return restored, problem


def find_rules(page: pymupdf.Page) -> list[pymupdf.Rect]:
    """Horizontal rules, whether drawn as lines or as thin rectangles."""
    rules = []
    for drawing in page.get_drawings():
        for item in drawing["items"]:
            if item[0] == "l":
                rect = pymupdf.Rect(item[1], item[2]).normalize()
                half = (drawing["width"] or 0) / 2
                rect = rect + (0, -half, 0, half)
            elif item[0] == "re":
                rect = pymupdf.Rect(item[1])
            else:
                continue
            if rect.height < 2 and rect.width > 10:
                rules.append(rect)
    return sorted(rules, key=lambda rect: rect.y0)


def overlaps(a: pymupdf.Rect, b: pymupdf.Rect) -> bool:
    return min(a.x1, b.x1) > max(a.x0, b.x0)


def split_lines(chars: list[Char]) -> list[list[Char]]:
    """Group characters by baseline. Each script character joins the character it follows."""
    main_size = Counter(round(char.size, 1) for char in chars).most_common(1)[0][0]
    lines: list[list[Char]] = []
    scripts = []
    for char in sorted(chars, key=lambda char: char.baseline):
        if char.size < SMALL * main_size:
            scripts.append(char)
        elif lines and char.baseline - lines[-1][-1].baseline < 1:
            lines[-1].append(char)
        else:
            lines.append([char])
    for script in sorted(scripts, key=lambda char: char.box.x0):
        # Candidates end where the script starts. A script raised or lowered by more than 0.6 em
        # belongs to another line.
        hosts = [
            (line, char)
            for line in lines
            for char in line
            if abs(char.box.x1 - script.box.x0) < 0.25 * main_size
            and abs(char.baseline - script.baseline) < 0.6 * main_size
        ]
        owners = {id(line) for line, _ in hosts}
        if len(owners) != 1:
            raise UncertainError(f"Petit caractère « {script.text} » sans ligne certaine")
        hosts[0][0].append(script)
    return [sorted(line, key=lambda char: char.box.x0) for line in lines]


def split_segments(line: list[Char], stream: list[Char | None]) -> list[Segment]:
    """Cut a line at gaps wider than one em, then take the raw text from the extraction order."""
    size = max(char.size for char in line)
    groups = [[line[0]]]
    for char in line[1:]:
        if char.box.x0 - max(other.box.x1 for other in groups[-1]) > size:
            groups.append([])
        groups[-1].append(char)

    segments = []
    for group in groups:
        first, last = min(c.index for c in group), max(c.index for c in group)
        extract = stream[first : last + 1]
        segment = Segment(group, raw_text=raw(extract), box=union(group))
        segment.restored_text, segment.problem = restore(extract)
        if [c.index for c in group] != [c.index for c in extract if c and not c.is_space]:
            segment.problem = "Ordre d'extraction différent de l'ordre affiché"
        segments.append(segment)
    return segments


def read_table(page: pymupdf.Page, caption: str) -> dict:
    """Read the ruled table under `caption`: columns, groups, and a verdict for each position."""
    stream = read_chars(page)
    printed = [char for char in stream if char and not char.is_space]

    starts = [match.start() for match in re.finditer(rf"^{re.escape(caption)}:", raw(stream), re.M)]
    if len(starts) != 1:
        raise UncertainError(f"Légende « {caption} » trouvée {len(starts)} fois")
    caption_bottom = stream[starts[0]].box.y1

    rules = [rule for rule in find_rules(page) if rule.y0 > caption_bottom]
    if not rules:
        raise UncertainError("Aucun filet sous la légende")
    full = [r for r in rules if abs(r.x0 - rules[0].x0) < 1 and abs(r.x1 - rules[0].x1) < 1]
    if len(full) < 3:
        raise UncertainError("Filets du tableau introuvables")
    top, header_rule, bottom = full[0], full[1], full[-1]
    # Another table of the same width would lend its rows to these headers.
    captions = re.finditer(r"^(?:Table|Figure) [0-9]+:", raw(stream), re.M)
    if any(top.y0 < stream[match.start()].box.y0 < bottom.y1 for match in captions):
        raise UncertainError("Une autre légende se trouve entre les filets du tableau")
    partial = [r for r in rules if top.y0 < r.y0 < header_rule.y0]

    inside = [c for c in printed if top.x0 - 1 < c.box.x0 and c.box.x1 < top.x1 + 1]
    header = [c for c in inside if top.y1 < c.baseline < header_rule.y0 + 1]
    body = [c for c in inside if header_rule.y1 < c.baseline < bottom.y0 + 1]
    if not header or not body:
        raise UncertainError("En-tête ou corps du tableau vide")

    titles = [segment for line in split_lines(header) for segment in split_segments(line, stream)]

    def rule_below(title: Segment) -> pymupdf.Rect | None:
        middle = (title.box.x0 + title.box.x1) / 2
        below = [r for r in partial if r.y0 > title.chars[0].baseline and r.x0 < middle < r.x1]
        return min(below, key=lambda r: r.y0) if below else None

    groups = [(title, rule) for title in titles if (rule := rule_below(title)) is not None]
    leaves = sorted((t for t in titles if rule_below(t) is None), key=lambda t: t.box.x0)
    if any(overlaps(a.box, b.box) for a, b in zip(leaves, leaves[1:], strict=False)):
        raise UncertainError("Intitulés de colonne superposés")

    columns = []
    for leaf in leaves:
        above = [
            (title, rule)
            for title, rule in groups
            if rule.x0 - 1 <= leaf.box.x0 and leaf.box.x1 <= rule.x1 + 1
        ]
        if len(above) > 1 or (not above and any(overlaps(leaf.box, r) for r in partial)):
            raise UncertainError(f"Groupe de la colonne « {leaf.raw_text} » introuvable")
        columns.append({"leaf": leaf, "group": above[0] if above else None, "extent": +leaf.box})

    # Two passes: assign each segment to the headers above it, then check the columns stay apart.
    rows = []
    for line in split_lines(body):
        cells: list[list[Segment]] = [[] for _ in columns]
        strays, spans = [], []
        for segment in split_segments(line, stream):
            under = [
                i for i, column in enumerate(columns) if overlaps(segment.box, column["leaf"].box)
            ]
            if len(under) == 1:
                cells[under[0]].append(segment)
                columns[under[0]]["extent"] |= segment.box
            elif under:
                spans.append((under, segment))
            else:
                strays.append(segment)
        rows.append((cells, spans, strays))
    crossing = {
        i
        for i, a in enumerate(columns)
        for j, b in enumerate(columns)
        if i != j and overlaps(a["extent"], b["extent"])
    }
    labels = Counter(cells[0][0].raw_text for cells, _, _ in rows if len(cells[0]) == 1)

    result = []
    for cells, spans, strays in rows:
        label = cells[0][0] if len(cells[0]) == 1 else None
        row_problem = ""
        if label is None:
            row_problem = "Ligne sans intitulé unique"
        elif labels[label.raw_text] > 1:
            row_problem = "Deux lignes portent le même intitulé"
        elif label.problem:
            row_problem = label.problem
        elif strays:
            row_problem = f"« {strays[0].raw_text} » n'est sous aucun intitulé de colonne"
        out = {"label": zone(label) if label else None, "cells": []}
        spanned = {i: (under, segment) for under, segment in spans for i in under}
        for i in range(1, len(columns)):
            if i in spanned:
                under, segment = spanned[i]
                if i == under[0]:
                    names = " et ".join(columns[j]["leaf"].raw_text for j in under)
                    out["cells"].append(
                        {
                            "columns": [j - 1 for j in under],
                            "status": "uncertain",
                            "reason": f"Valeur à cheval sur les colonnes {names}",
                            **zone(segment),
                        }
                    )
                continue
            found = cells[i]
            cell = {"columns": [i - 1], "status": "located" if found else "empty", "reason": ""}
            if found:
                cell |= zone(found[0])
            if len(found) > 1:
                cell["reason"] = "Plusieurs valeurs dans la cellule"
            elif found and found[0].problem:
                cell["reason"] = found[0].problem
            elif found and any(found[0].box.intersects(rule) for rule in rules):
                cell["reason"] = "La zone touche un filet du tableau"
            elif i in crossing or 0 in crossing:
                cell["reason"] = "Colonnes qui se chevauchent"
            cell["reason"] = row_problem or cell["reason"]
            if cell["reason"]:
                cell["status"] = "uncertain"
            out["cells"].append(cell)
        result.append(out)

    return {
        "stub": columns[0]["leaf"].raw_text,
        "columns": [
            {
                "leaf": zone(column["leaf"]),
                "group": zone(column["group"][0]) if column["group"] else None,
                "group_rule": column["group"][1] if column["group"] else None,
            }
            for column in columns[1:]
        ],
        "rows": result,
    }


def zone(segment: Segment) -> dict:
    return {
        "raw_text": segment.raw_text,
        "restored_text": segment.restored_text,
        "rects": [segment.box],
    }
