"""The outline of an article: its sections, and where the text of each one begins."""

from __future__ import annotations

import pymupdf
import pytest

from aplomb.outline import outline
from aplomb.pdf.passages import read_passages
from tests.support.fake_arxiv import FIXTURE_PDF


def passage(section: str | None, text: str, kind: str = "paragraph") -> dict:
    return {"section": section, "text": text, "kind": kind}


def titles(passages: list[dict]) -> list[str]:
    return [section["title"] for section in outline(passages)]


def test_the_sections_of_the_fixture_are_in_reading_order():
    with pymupdf.open(FIXTURE_PDF) as pdf:
        sections = outline([p.as_dict() for p in read_passages(pdf)])
    names = [section["title"] for section in sections]
    assert names[:2] == ["Abstract", "1 Introduction"]
    assert names.index("4 Limitations") < names.index("5 Conclusion") < names.index("References")
    limits = next(s for s in sections if s["title"] == "4 Limitations")
    assert limits["passage"]["page"] == 3
    assert limits["passage"]["text"].startswith("The gate looks at one token")


def test_a_section_opens_on_its_text_not_on_a_floating_table():
    table = passage("5.2 Evaluation", "Table 5: Scores.", "table")
    text = passage("5.2 Evaluation", "We evaluate the model.")
    assert outline([table, text]) == [{"title": "5.2 Evaluation", "passage": text}]


@pytest.mark.parametrize("title", [None, "Y = XW + b, (3)"])
def test_a_text_without_a_title_is_not_a_section(title):
    assert outline([passage(title, "Some text.")]) == []


def test_two_sections_with_the_same_title_stay_two():
    found = [passage("Limitations", "a"), passage("A Data", "b"), passage("Limitations", "c")]
    assert titles(found) == ["Limitations", "A Data", "Limitations"]


def test_a_title_without_text_of_its_own_is_listed_with_its_first_subsection():
    text = passage("6.1 Rivers", "Some text.") | {"above": ["6 Results"]}
    assert titles([passage("5 Tests", "Text."), text]) == ["5 Tests", "6 Results", "6.1 Rivers"]
