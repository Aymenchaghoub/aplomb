"""Check that the versioned test PDF still contains every case listed in expected.json."""

from __future__ import annotations

import json
import re
import unicodedata
from collections.abc import Iterator
from pathlib import Path

import fitz
import pytest

FIXTURE_DIR = Path(__file__).parent / "fixtures" / "pdf"
EXPECTED = json.loads((FIXTURE_DIR / "expected.json").read_text(encoding="utf-8"))
CASES = EXPECTED["cases"]

# The normalization allowed by ADR 0001, and nothing more.
LIGATURES = {"\ufb00": "ff", "\ufb01": "fi", "\ufb02": "fl", "\ufb03": "ffi", "\ufb04": "ffl"}
LINE_END_HYPHEN = re.compile(r"(?<=[^\W\d_])-\n(?=[^\W\d_])")


def _normalize(text: str) -> str:
    text = LINE_END_HYPHEN.sub("", unicodedata.normalize("NFC", text))
    for ligature, letters in LIGATURES.items():
        text = text.replace(ligature, letters)
    return " ".join(text.split())


def _raw_text(page: fitz.Page) -> str:
    return page.get_text("text", flags=fitz.TEXTFLAGS_TEXT | fitz.TEXT_PRESERVE_LIGATURES)


def _spans(page: fitz.Page) -> list[dict]:
    lines = [line for block in page.get_text("dict")["blocks"] for line in block.get("lines", [])]
    return [span for line in lines for span in line["spans"] if span["text"].strip()]


def _center(span: dict) -> float:
    return (span["bbox"][0] + span["bbox"][2]) / 2


def _same_line(spans: list[dict], reference: dict) -> list[dict]:
    baseline = reference["origin"][1]
    line = [span for span in spans if abs(span["origin"][1] - baseline) < 0.5]
    return sorted(line, key=_center)


@pytest.fixture(scope="module")
def pdf() -> Iterator[fitz.Document]:
    with fitz.open(FIXTURE_DIR / EXPECTED["pdf"]) as document:
        yield document


def test_page_count(pdf: fitz.Document) -> None:
    assert pdf.page_count == EXPECTED["page_count"]


def test_fonts_are_embedded(pdf: fitz.Document) -> None:
    fonts = {font[3]: font[1] for page in pdf for font in page.get_fonts()}
    assert fonts
    assert [name for name, extension in fonts.items() if extension == "n/a"] == []


@pytest.mark.parametrize("name", CASES)
def test_text_is_at_the_expected_page_and_occurrence(pdf: fitz.Document, name: str) -> None:
    case = CASES[name]
    assert _normalize(case["raw_text"]) == case["text"]

    counts = {str(page.number + 1): _normalize(_raw_text(page)).count(case["text"]) for page in pdf}
    assert {page: count for page, count in counts.items() if count} == case["occurrences_by_page"]

    page_text = _raw_text(pdf[case["page"] - 1])
    starts = [match.start() for match in re.finditer(re.escape(case["raw_text"]), page_text)]
    occurrences = [_normalize(page_text[:start]).count(case["text"]) + 1 for start in starts]
    assert case["occurrence"] in occurrences


def test_line_breaks() -> None:
    assert "\n" not in CASES["simple_sentence"]["raw_text"]
    assert CASES["two_lines"]["raw_text"].count("\n") == 1
    assert "-\n" not in CASES["two_lines"]["raw_text"]


def test_ligatures_are_single_characters() -> None:
    case = CASES["ligature"]
    assert case["ligatures"]
    for ligature in case["ligatures"]:
        assert ligature in LIGATURES
        assert ligature in case["raw_text"]


def test_word_is_hyphenated_at_line_end() -> None:
    case = CASES["hyphenated_word"]
    assert case["word"] in case["text"]
    assert case["word"] not in case["raw_text"]
    assert case["word"] in case["raw_text"].replace("-\n", "")


def test_exponent_is_smaller_and_raised(pdf: fitz.Document) -> None:
    case = CASES["superscript"]
    spans = _spans(pdf[case["page"] - 1])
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
    assert exponent["flags"] & fitz.TEXT_FONT_SUPERSCRIPT


@pytest.mark.parametrize("name", ["table_cell", "table_neighbour_cell"])
def test_cell_matches_its_row_and_column(pdf: fitz.Document, name: str) -> None:
    case = CASES[name]
    spans = _spans(pdf[case["page"] - 1])

    header = next(
        line
        for span in spans
        if span["text"].strip() == "Model" and len(line := _same_line(spans, span)) > 1
    )
    columns = [span for span in header if span["text"].strip() == case["column"]]
    group = next(span for span in spans if span["text"].strip() == case["column_group"])
    column = min(columns, key=lambda span: abs(_center(span) - _center(group)))

    label = next(span for span in spans if span["text"].strip() == case["row"])
    row = _same_line(spans, label)
    assert row[0] is label
    [cell] = [span for span in row if abs(_center(span) - _center(column)) < 3]
    assert cell["text"].strip() == case["text"]

    # The same number also appears in the prose: the cell must be the expected occurrence.
    until_cell = spans[: spans.index(cell) + 1]
    assert sum(span["text"].count(case["text"]) for span in until_cell) == case["occurrence"]


def test_confusable_rows_are_adjacent(pdf: fitz.Document) -> None:
    case, neighbour = CASES["table_cell"], CASES["table_neighbour_cell"]
    assert (case["page"], case["column"]) == (neighbour["page"], neighbour["column"])
    assert sorted(case["text"]) == sorted(neighbour["text"]) and case["text"] != neighbour["text"]

    spans = _spans(pdf[case["page"] - 1])
    baselines = {span["text"].strip(): span["origin"][1] for span in spans}
    top, bottom = sorted((baselines[case["row"]], baselines[neighbour["row"]]))
    left = min(span["bbox"][0] for span in spans if span["text"].strip() == case["row"])
    labels = [span for span in spans if abs(span["bbox"][0] - left) < 1]
    assert not [span for span in labels if top + 0.5 < span["origin"][1] < bottom - 0.5]


def test_table_has_horizontal_rules_only(pdf: fitz.Document) -> None:
    lines = [drawing["rect"] for drawing in pdf[CASES["table_cell"]["page"] - 1].get_drawings()]
    assert len(lines) >= 3
    assert all(line.width > line.height for line in lines)
