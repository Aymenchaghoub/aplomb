# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = ["pymupdf==1.24.14"]
# ///
"""PROTOTYPE, throwaway (issue #9). Write the PyMuPDF position of each passage to public/."""

from __future__ import annotations

import hashlib
import json
from itertools import groupby
from pathlib import Path

import pymupdf

HERE = Path(__file__).parent
FIXTURE_DIR = HERE.parents[1] / "tests" / "fixtures" / "pdf"
PUBLIC = HERE / "public"
CASES = ["simple_sentence", "two_lines", "repeated_text", "ligature", "hyphenated_word"]


def extract_chars(page: pymupdf.Page) -> list[tuple[str, int, pymupdf.Rect | None]]:
    """Every character in extraction order, with its line number and its box."""
    flags = pymupdf.TEXTFLAGS_TEXT | pymupdf.TEXT_PRESERVE_LIGATURES
    chars: list[tuple[str, int, pymupdf.Rect | None]] = []
    blocks = page.get_text("rawdict", flags=flags)["blocks"]
    lines = [line for block in blocks for line in block.get("lines", [])]
    for number, line in enumerate(lines):
        chars += [
            (char["c"], number, pymupdf.Rect(char["bbox"]))
            for span in line["spans"]
            for char in span["chars"]
        ]
        chars.append(("\n", number, None))
    return chars


def locate(page: pymupdf.Page, raw_text: str, occurrence: int) -> dict:
    """Pick the passage by its rank in the extracted characters, one box per line."""
    chars = extract_chars(page)
    text = "".join(char for char, _, _ in chars)
    start = -1
    for _ in range(occurrence):
        start = text.index(raw_text, start + 1)
    selected = [char for char in chars[start : start + len(raw_text)] if char[2] is not None]

    to_pdf = ~page.transformation_matrix
    rects = []
    for _, line in groupby(selected, key=lambda char: char[1]):
        box = pymupdf.Rect()
        for _, _, char_box in line:
            box |= char_box
        rects.append([round(value, 4) for value in box * to_pdf])
    return {
        "page": page.number + 1,
        "occurrence": occurrence,
        "raw_text": text[start : start + len(raw_text)],
        "rects": rects,
    }


def main() -> None:
    # The default boxes are taller than the line pitch and would cover neighbouring lines.
    pymupdf.TOOLS.set_small_glyph_heights(True)
    expected = json.loads((FIXTURE_DIR / "expected.json").read_text(encoding="utf-8"))["cases"]
    pdf_bytes = (FIXTURE_DIR / "fixture.pdf").read_bytes()

    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as pdf:
        passages = {
            name: locate(
                pdf[expected[name]["page"] - 1],
                expected[name]["raw_text"],
                expected[name]["occurrence"],
            )
            for name in CASES
        }
        # The wrong copy of the repeated text, only used by measure.ts as a trap.
        wrong_copy = locate(pdf[0], expected["repeated_text"]["raw_text"], 1)

    PUBLIC.mkdir(exist_ok=True)
    (PUBLIC / "fixture.pdf").write_bytes(pdf_bytes)
    # Same pages, different fingerprint: a PDF comment is added after the end of the file.
    (PUBLIC / "fixture-other.pdf").write_bytes(pdf_bytes + b"%\n")
    positions = {
        "extractor": f"PyMuPDF {pymupdf.VersionBind}",
        "sha256": hashlib.sha256(pdf_bytes).hexdigest(),
        "passages": passages,
        "wrong_copy": wrong_copy,
    }
    text = json.dumps(positions, indent=2, ensure_ascii=False)
    (PUBLIC / "positions.json").write_text(text + "\n", encoding="utf-8")
    print(text)


if __name__ == "__main__":
    main()
