# /// script
# requires-python = ">=3.11"
# dependencies = ["pikepdf==10.19.0"]
# ///
"""PROTOTYPE, throwaway (issue #9). Copy the test PDF with one passage drawn in white.

The ink that disappears once rendered by PDF.js is the reference of measure.ts. Only two colour
operators are added to the original page: no glyph moves. PyMuPDF is not involved: pikepdf relies
on qpdf.
"""

from __future__ import annotations

import json
from pathlib import Path

import pikepdf
from pikepdf import Operator

HERE = Path(__file__).parent
FIXTURE_DIR = HERE.parents[1] / "tests" / "fixtures" / "pdf"
WITNESSES = HERE / "witnesses"
CASES = ["simple_sentence", "two_lines", "repeated_text", "ligature", "hyphenated_word"]
# Codes of the ligatures in the T1 font encoding chosen by fixture.tex.
T1_LIGATURES = {"\ufb00": 0x1B, "\ufb01": 0x1C, "\ufb02": 0x1D, "\ufb03": 0x1E, "\ufb04": 0x1F}

WHITE = ([1], Operator("g"))
BLACK = ([0], Operator("g"))


def erase(pdf: pikepdf.Pdf, page: pikepdf.Page, raw_text: str, occurrence: int) -> None:
    instructions = [(i.operands, i.operator) for i in pikepdf.parse_content_stream(page)]
    assert not {"Tj", "'", '"', "Do", "rg", "k"} & {str(op) for _, op in instructions}
    # TeX writes spaces as moves, so neither the stream nor the needle has any.
    stream = b"".join(
        bytes(item)
        for operands, operator in instructions
        if str(operator) == "TJ"
        for item in operands[0]
        if isinstance(item, pikepdf.String)
    )
    needle = bytes(T1_LIGATURES.get(char) or ord(char) for char in "".join(raw_text.split()))
    start = -1
    for _ in range(occurrence):
        start = stream.index(needle, start + 1)
    switches = {start: WHITE, start + len(needle): BLACK}

    edited, position = [], 0
    for operands, operator in instructions:
        if str(operator) != "TJ":
            edited.append((operands, operator))
            continue
        items: list = []
        for item in operands[0]:
            if not isinstance(item, pikepdf.String):
                items.append(item)
                continue
            for byte in bytes(item):
                if position in switches:
                    # Splitting a TJ array in two leaves every glyph at the same place.
                    edited += [([pikepdf.Array(items)], operator), switches[position]]
                    items = []
                items.append(pikepdf.String(bytes([byte])))
                position += 1
        edited.append(([pikepdf.Array(items)], operator))
    page.Contents = pdf.make_stream(pikepdf.unparse_content_stream(edited))


def main() -> None:
    expected = json.loads((FIXTURE_DIR / "expected.json").read_text(encoding="utf-8"))["cases"]
    WITNESSES.mkdir(exist_ok=True)
    for name in CASES:
        case = expected[name]
        with pikepdf.open(FIXTURE_DIR / "fixture.pdf") as pdf:
            erase(pdf, pdf.pages[case["page"] - 1], case["raw_text"], case["occurrence"])
            pdf.save(WITNESSES / f"{name}.pdf", deterministic_id=True)


if __name__ == "__main__":
    main()
