"""Check that the versioned test PDF still contains every case listed in expected.json."""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Iterator
from pathlib import Path

import pymupdf
import pytest

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "pdf"
EXPECTED = json.loads((FIXTURE_DIR / "expected.json").read_text(encoding="utf-8"))
CASES = EXPECTED["cases"]

# The normalization allowed by ADR 0001, and nothing more.
LIGATURES = {"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl"}
BASELINE_TOLERANCE = 0.5
LINE_END_HYPHEN = re.compile(r"(?<=[^\W\d_])-\n(?=[^\W\d_])")


def _normalize(text: str) -> str:
    text = LINE_END_HYPHEN.sub("", unicodedata.normalize("NFC", text))
    for ligature, letters in LIGATURES.items():
        text = text.replace(ligature, letters)
    return " ".join(text.split())


def _page(pdf: pymupdf.Document, case: dict) -> pymupdf.Page:
    return pdf[case["page"] - 1]


def _raw_text(page: pymupdf.Page) -> str:
    return page.get_text("text", flags=pymupdf.TEXTFLAGS_TEXT | pymupdf.TEXT_PRESERVE_LIGATURES)


def _lines(page: pymupdf.Page) -> list[dict]:
    return [line for block in page.get_text("dict")["blocks"] for line in block.get("lines", [])]


def _spans(page: pymupdf.Page) -> list[dict]:
    """Printed spans, without the cuts around the spaces that MuPDF adds by itself.

    Since MuPDF 1.25, « Quillon (base) » comes in three spans of the same font: the space is not
    written in the PDF, and is marked as added.
    """
    spans: list[dict] = []
    for line in _lines(page):
        whole: list[dict] = []
        for span in line["spans"]:
            last = whole[-1] if whole else None
            if last and all(last[key] == span[key] for key in ("font", "size", "flags")):
                last["text"] += span["text"]
                last["bbox"] = (*last["bbox"][:2], span["bbox"][2], last["bbox"][3])
            else:
                whole.append(dict(span))
        spans += [span for span in whole if span["text"].strip()]
    return spans


def _find_span(spans: list[dict], text: str) -> dict:
    return next(span for span in spans if span["text"].strip() == text)


def _center(span: dict) -> float:
    return (span["bbox"][0] + span["bbox"][2]) / 2


def _same_line(spans: list[dict], reference: dict) -> list[dict]:
    baseline = reference["origin"][1]
    line = [span for span in spans if abs(span["origin"][1] - baseline) < BASELINE_TOLERANCE]
    return sorted(line, key=_center)


@pytest.fixture(scope="module")
def pdf() -> Iterator[pymupdf.Document]:
    with pymupdf.open(FIXTURE_DIR / EXPECTED["pdf"]) as document:
        yield document


def test_page_count(pdf: pymupdf.Document) -> None:
    assert pdf.page_count == EXPECTED["page_count"]


def test_fonts_are_embedded(pdf: pymupdf.Document) -> None:
    fonts = {font[3]: font[1] for page in pdf for font in page.get_fonts()}
    assert fonts
    assert [name for name, extension in fonts.items() if extension == "n/a"] == []


@pytest.mark.parametrize("name", CASES)
def test_text_is_at_the_expected_page_and_occurrence(pdf: pymupdf.Document, name: str) -> None:
    case = CASES[name]
    text = case["normalized_text"]
    assert _normalize(case["raw_text"]) == text

    counts = {str(page.number + 1): _normalize(_raw_text(page)).count(text) for page in pdf}
    assert {page: count for page, count in counts.items() if count} == case["occurrences_by_page"]

    page_text = _raw_text(_page(pdf, case))
    starts = [match.start() for match in re.finditer(re.escape(case["raw_text"]), page_text)]
    occurrences = [_normalize(page_text[:start]).count(text) + 1 for start in starts]
    assert case["occurrence"] in occurrences


def test_simple_sentence_has_no_line_break() -> None:
    assert "\n" not in CASES["simple_sentence"]["raw_text"]


@pytest.mark.parametrize("name", ["two_lines", "hyphenated_word"])
def test_line_break_is_visible_on_the_page(pdf: pymupdf.Document, name: str) -> None:
    # PyMuPDF also emits "\n" at a wide gap inside a line, so the text alone proves nothing.
    case = CASES[name]
    first, second = case["raw_text"].split("\n")
    assert first.endswith("-") == (name == "hyphenated_word")

    lines = [
        ("".join(span["text"] for span in line["spans"]).strip(), line["spans"][0])
        for line in _lines(_page(pdf, case))
    ]
    [(top, bottom)] = [
        (start, next_start)
        for (text, start), (next_text, next_start) in zip(lines, lines[1:], strict=False)
        if text.endswith(first) and next_text.startswith(second)
    ]
    assert bottom["origin"][1] - top["origin"][1] > top["size"]


def test_repeated_text_is_a_real_trap(pdf: pymupdf.Document) -> None:
    # A search for the raw text must hit a wrong copy first.
    case = CASES["repeated_text"]
    assert case["occurrence"] > 1
    assert _raw_text(_page(pdf, case)).count(case["raw_text"]) >= case["occurrence"]


def test_ligatures_are_single_characters() -> None:
    case = CASES["ligature"]
    assert case["ligatures"]
    for ligature in case["ligatures"]:
        assert ligature in LIGATURES
        assert ligature in case["raw_text"]


def test_word_is_hyphenated_at_line_end() -> None:
    case = CASES["hyphenated_word"]
    assert case["word"] in case["normalized_text"]
    assert case["word"] not in case["raw_text"]
    assert case["word"] in case["raw_text"].replace("-\n", "")


def test_exponent_is_smaller_and_raised(pdf: pymupdf.Document) -> None:
    case = CASES["superscript"]
    spans = _spans(_page(pdf, case))
    pairs = [
        (base, exponent)
        for base, exponent, following in zip(spans, spans[1:], spans[2:], strict=False)
        if base["text"].endswith(case["base"])
        and exponent["text"].strip() == case["exponent"]
        and following["text"].strip().startswith("operations")
    ]
    assert len(pairs) == 1
    base, exponent = pairs[0]
    assert exponent["size"] < 0.8 * base["size"]
    assert exponent["origin"][1] < base["origin"][1] - 2
    assert exponent["flags"] & pymupdf.TEXT_FONT_SUPERSCRIPT


@pytest.mark.parametrize("name", ["table_cell", "table_neighbour_cell"])
def test_cell_matches_its_row_and_column(pdf: pymupdf.Document, name: str) -> None:
    case = CASES[name]
    spans = _spans(_page(pdf, case))

    header = next(
        line
        for span in spans
        if span["text"].strip() == "Model" and len(line := _same_line(spans, span)) > 1
    )
    columns = [span for span in header if span["text"].strip() == case["column"]]
    group = _find_span(spans, case["column_group"])
    column = min(columns, key=lambda span: abs(_center(span) - _center(group)))

    label = _find_span(spans, case["row"])
    row = _same_line(spans, label)
    assert row[0] is label
    [cell] = [span for span in row if abs(_center(span) - _center(column)) < 3]
    assert cell["text"].strip() == case["normalized_text"]

    # The same number also appears in the prose: the cell must be the expected occurrence.
    until_cell = spans[: spans.index(cell) + 1]
    counts = [span["text"].count(case["normalized_text"]) for span in until_cell]
    assert sum(counts) == case["occurrence"]


def test_confusable_rows_are_adjacent(pdf: pymupdf.Document) -> None:
    case, neighbour = CASES["table_cell"], CASES["table_neighbour_cell"]
    assert (case["page"], case["column"]) == (neighbour["page"], neighbour["column"])
    value, neighbour_value = case["normalized_text"], neighbour["normalized_text"]
    assert value != neighbour_value
    assert sorted(value) == sorted(neighbour_value)

    spans = _spans(_page(pdf, case))
    label = _find_span(spans, case["row"])
    labels = [span for span in spans if abs(span["bbox"][0] - label["bbox"][0]) < 1]
    rows = [span["text"].strip() for span in sorted(labels, key=lambda span: span["origin"][1])]
    assert abs(rows.index(case["row"]) - rows.index(neighbour["row"])) == 1


def test_table_has_horizontal_rules_only(pdf: pymupdf.Document) -> None:
    lines = [drawing["rect"] for drawing in _page(pdf, CASES["table_cell"]).get_drawings()]
    assert len(lines) >= 3
    assert all(line.width > line.height for line in lines)
