# /// script
# requires-python = ">=3.11"
# dependencies = ["pikepdf==10.19.0"]
# ///
"""PROTOTYPE, throwaway (issues #9 and #10). Copy a PDF with one passage drawn in white.

The ink that disappears once rendered by PDF.js is the reference of measure.ts. Only two colour
operators are added to the original page: no glyph moves. PyMuPDF is not involved: pikepdf relies
on qpdf, and table cells are found from the annotations, row by row.
"""

from __future__ import annotations

import json
import re
import sys
from pathlib import Path

import pikepdf
from pikepdf import Operator

HERE = Path(__file__).parent
FIXTURE_DIR = HERE.parents[1] / "tests" / "fixtures" / "pdf"
SENTENCES = ["simple_sentence", "two_lines", "repeated_text", "ligature", "hyphenated_word"]
# Codes in the TeX fonts: T1 ligatures, then symbols, and the full stop which differs in formulas.
CODES = {
    "\ufb00": b"\x1b",
    "\ufb01": b"\x1c",
    "\ufb02": b"\x1d",
    "\ufb03": b"\x1e",
    "\ufb04": b"\x1f",
}
CODES |= {"·": b"\x01", "×": b"\x02", "−": b"\x00", ".": b"[.:]"}

WHITE = ([1], Operator("g"))
BLACK = ([0], Operator("g"))


def pattern(text: str) -> bytes:
    """TeX writes spaces as moves, so neither the stream nor the pattern has any."""
    return b"".join(CODES.get(char) or re.escape(char.encode()) for char in "".join(text.split()))


def show_text(page: pikepdf.Page) -> tuple[list, bytes]:
    instructions = []
    for instruction in pikepdf.parse_content_stream(page):
        operands, operator = instruction.operands, str(instruction.operator)
        assert operator not in {"'", '"'}
        if operator == "Tj":
            operands, operator = [pikepdf.Array([operands[0]])], "TJ"
        instructions.append((operands, operator))
    stream = b"".join(
        bytes(item)
        for operands, operator in instructions
        if operator == "TJ"
        for item in operands[0]
        if isinstance(item, pikepdf.String)
    )
    return instructions, stream


def erase(pdf: pikepdf.Pdf, page: pikepdf.Page, start: int, end: int) -> None:
    instructions, _ = show_text(page)
    colour, before = BLACK, BLACK
    edited, position = [], 0
    for operands, operator in instructions:
        if operator in {"g", "rg", "k", "sc", "scn"}:
            assert not start < position < end, "colour change inside the passage"
            colour = (operands, Operator(operator))
        if operator != "TJ":
            edited.append((operands, Operator(operator)))
            continue
        items: list = []
        for item in operands[0]:
            if not isinstance(item, pikepdf.String):
                items.append(item)
                continue
            for byte in bytes(item):
                if position in (start, end):
                    # Splitting a TJ array in two leaves every glyph at the same place.
                    before = colour if position == start else before
                    switch = WHITE if position == start else before
                    edited += [([pikepdf.Array(items)], Operator("TJ")), switch]
                    items = []
                items.append(pikepdf.String(bytes([byte])))
                position += 1
        edited.append(([pikepdf.Array(items)], Operator("TJ")))
    page.Contents = pdf.make_stream(pikepdf.unparse_content_stream(edited))


def write(source: Path, target: Path, page: int, find) -> None:
    with pikepdf.open(source) as pdf:
        _, stream = show_text(pdf.pages[page - 1])
        erase(pdf, pdf.pages[page - 1], *find(stream))
        target.parent.mkdir(parents=True, exist_ok=True)
        pdf.save(target, deterministic_id=True)


def occurrence(text: str, rank: int = 1, only: bool = False):
    def find(stream: bytes) -> tuple[int, int]:
        matches = list(re.finditer(pattern(text), stream, re.S))
        assert not only or len(matches) == 1, f"{text}: {len(matches)} matches"
        return matches[rank - 1].span()

    return find


def cell(row: dict, index: int):
    """The whole annotated row must appear exactly once in the page, then the cell is cut out."""

    def find(stream: bytes) -> tuple[int, int]:
        values = [value["merged"] if isinstance(value, dict) else value for value in row["cells"]]
        parts = [b"(" + pattern((value or "").replace("^", "")) + b")" for value in values]
        matches = list(re.finditer(pattern(row["label"]) + b"".join(parts), stream, re.S))
        assert len(matches) == 1, f"{row['label']}: {len(matches)} matches"
        return matches[0].span(index + 1)

    return find


def write_annotated(source: Path, annotation: Path, target: Path) -> None:
    truth = json.loads(annotation.read_text(encoding="utf-8"))
    for name, case in truth["passages"].items():
        write(source, target / f"{name}.pdf", case["page"], occurrence(case["raw_text"], only=True))
        # Tight lines touch each other: one more witness per line tells which ink is whose.
        lines = case["raw_text"].split("\n")
        for number, line in enumerate(lines if len(lines) > 1 else [], 1):
            write(
                source,
                target / f"{name}-line{number}.pdf",
                case["page"],
                occurrence(line, only=True),
            )
    count = len(truth["passages"])
    for number, row in enumerate(truth["table"]["rows"], 1):
        for index, value in enumerate(row["cells"]):
            if value is None:
                continue
            columns = f"{index + 1}-{index + 2}" if isinstance(value, dict) else f"{index + 1}"
            write(
                source,
                target / f"r{number}c{columns}.pdf",
                truth["table"]["page"],
                cell(row, index),
            )
            count += 1
    print(f"{count} witnesses in {target.relative_to(HERE)}")


def main() -> None:
    fixture = FIXTURE_DIR / "fixture.pdf"
    if "--sentences" in sys.argv:
        expected = json.loads((FIXTURE_DIR / "expected.json").read_text(encoding="utf-8"))["cases"]
        for name in SENTENCES:
            case = expected[name]
            find = occurrence(case["raw_text"], case["occurrence"])
            write(fixture, HERE / "witnesses" / f"{name}.pdf", case["page"], find)
        return
    # Rebuilt for each measurement and never versioned.
    local = HERE / "local"
    write_annotated(fixture, HERE / "annotations" / "fixture.json", local / "witnesses" / "fixture")
    if (local / "attention.pdf").exists() and (local / "annotations" / "attention.json").exists():
        write_annotated(
            local / "attention.pdf",
            local / "annotations" / "attention.json",
            local / "witnesses" / "attention",
        )


if __name__ == "__main__":
    main()
