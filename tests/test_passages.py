"""An article cut into passages: text, place on the page, tables and doubts (ADR 0001)."""

from __future__ import annotations

import json
import re
import unicodedata
from pathlib import Path

import pymupdf
import pytest

from aplomb.pdf.passages import read_passages
from tests.support.app import App
from tests.support.fake_arxiv import FIXTURE_PDF, FakeArxiv
from tests.support.pages import SENTENCE, SIZE, Page

CASES = json.loads((FIXTURE_PDF.parent / "expected.json").read_text())["cases"]
MODELS = [("Model", "EN-DE", "EN-FR"), ("Alder", "21.5", "33.1"), ("Birch", "22.4", "34.7")]
OTHERS = [("Model", "EN-DE", "EN-FR"), ("Cedar", "11.5", "13.1"), ("Dogwood", "12.4", "14.7")]


@pytest.fixture(autouse=True)
def small_glyph_heights():
    pymupdf.TOOLS.set_small_glyph_heights(True)


@pytest.fixture(scope="module")
def fixture() -> list[dict]:
    pymupdf.TOOLS.set_small_glyph_heights(True)
    with pymupdf.open(FIXTURE_PDF) as pdf:
        return [passage.as_dict() for passage in read_passages(pdf)]


def read(page: Page) -> list[dict]:
    return [passage.as_dict() for passage in read_passages(page.pdf)]


def only_table(page: Page) -> dict:
    (table,) = [passage["table"] for passage in read(page) if passage["table"]]
    return table


def values(table: dict) -> dict[tuple[str, str], str]:
    names = [column["name"] for column in table["columns"]]
    return {
        (row["label"], names[cell["column"]]): cell["text"]
        for row in table["rows"]
        for cell in row["cells"]
        if not cell["problem"] and not row["problem"]
    }


def found_in(passages: list[dict], case: str) -> dict:
    """The passage that holds the right copy, counted in reading order on its page."""
    wanted = CASES[case]
    text = wanted.get("restored_text", wanted["normalized_text"])
    left = wanted["occurrence"]
    for passage in passages:
        if passage["page"] != wanted["page"]:
            continue
        count = passage["text"].count(text)
        if count >= left:
            return passage
        left -= count
    raise AssertionError(f"{text!r} is in no passage of page {wanted['page']}")


def printed_in(passage: dict, path: Path = FIXTURE_PDF) -> str:
    """Read the zone with another function of PyMuPDF than the one used by the import."""
    with pymupdf.open(path) as pdf:
        page = pdf[passage["page"] - 1]
        texts = []
        for rect in passage["rects"]:
            box = pymupdf.Rect(rect) * page.transformation_matrix
            box.normalize()
            words = [
                word[4]
                for word in page.get_text("words")
                if box.contains(pymupdf.Point((word[0] + word[2]) / 2, (word[1] + word[3]) / 2))
            ]
            texts.append(" ".join(words))
    text = unicodedata.normalize("NFKC", "\n".join(texts))
    return " ".join(re.sub(r"(?<=[a-z])-\n(?=[a-z])", "", text).split())


class TestPlace:
    @pytest.mark.parametrize(
        ("case", "section"),
        [
            ("simple_sentence", "2.1 Relay layer"),
            ("two_lines", "2.1 Relay layer"),
            ("repeated_text", "1 Introduction"),
            ("ligature", "2.2 Gate budget"),
            ("hyphenated_word", "1 Introduction"),
        ],
    )
    def test_the_sentences_are_located(self, fixture, case: str, section: str):
        passage = found_in(fixture, case)
        assert passage["section"] == section
        assert passage["problem"] == ""
        assert CASES[case]["normalized_text"] in printed_in(passage)

    def test_the_zone_holds_the_passage_and_nothing_else(self, fixture):
        for passage in fixture:
            has_script = any("^" in number["text"] for number in passage["numbers"])
            if passage["kind"] == "paragraph" and not has_script and "∗" not in passage["text"]:
                if "gl,t" not in passage["text"] and "token t in" not in passage["text"]:
                    assert printed_in(passage) == passage["text"]

    def test_raw_text_is_kept(self, fixture):
        assert CASES["ligature"]["raw_text"] in found_in(fixture, "ligature")["raw"]
        assert CASES["hyphenated_word"]["raw_text"] in found_in(fixture, "hyphenated_word")["raw"]

    def test_another_text_in_the_zone_makes_the_place_uncertain(self):
        page = Page()
        page.write(72, 200, SENTENCE)
        page.write(75, 203, "Another sentence is printed over the first one by mistake.")
        assert any(passage["problem"] for passage in read(page))

    def test_sections_and_running_heads(self, fixture):
        sections = {passage["section"] for passage in fixture}
        assert {"Abstract", "4 Limitations", "5 Conclusion", "References"} <= sections
        assert {p["kind"] for p in fixture if p["section"] == "References"} == {"reference"}

    @pytest.mark.parametrize("lower", [0, 5, 7])
    def test_a_fraction_inside_a_line_does_not_cut_the_sentence(self, lower: int):
        page = Page()
        page.write(72, 200, "The invented score is close to the first one, except for the factor")
        page.write(72, 212, "of")
        page.write(89, 208.5, "1", size=7)
        page.write(86, 212 + lower, "d")
        page.write(92, 213.5 + lower, "k", size=7)
        page.write(98, 212, ". The second invented score needs a network with one layer and")
        page.write(72, 224, "a longer training on the same invented corpus.")
        (passage,) = [passage for passage in read(page) if "second" in passage["text"]]
        assert passage["text"].startswith("The invented score")
        assert passage["text"].endswith("invented corpus.")
        assert "dk" in passage["text"]

    def test_an_index_under_an_exponent_does_not_cut_the_sentence(self):
        page = Page()
        page.write(72, 200, "The second step treats the invented constants called c")
        page.write(310, 196, "FP32", size=7)
        page.write(310, 203, "2", size=7)
        page.write(330, 200, "of the first step as")
        page.write(72, 212, "inputs to a second step on the same invented corpus.")
        (passage,) = [passage for passage in read(page) if "second" in passage["text"]]
        assert passage["text"].endswith("invented corpus.")

    def test_two_columns_are_not_joined(self):
        page = Page()
        for x, side in ((72, "left"), (310, "right")):
            for i in range(4):
                page.write(x, 200 + 12 * i, f"The {side} column has its own short words")
        found = [passage["text"] for passage in read(page) if "column" in passage["text"]]
        assert len(found) == 2
        assert not any("left" in text and "right" in text for text in found)

    def test_a_long_paragraph_is_cut_between_sentences(self):
        page = Page()
        for i in range(24):
            page.write(72, 140 + 12 * i, f"{SENTENCE} It has many lines.")
        long = [passage for passage in read(page) if passage["page"] == 1][1:]
        assert len(long) > 1
        assert all(len(passage["text"]) <= 1100 for passage in long)
        assert all(passage["text"].endswith(".") for passage in long)


class TestNumbers:
    def test_a_power_of_ten_is_restored(self, fixture):
        passage = found_in(fixture, "superscript")
        (number,) = [n for n in passage["numbers"] if n["text"].endswith("10^17")]
        assert not number["doubtful"]
        assert "1017" in passage["raw"]

    def test_a_note_mark_glued_to_a_number_is_doubtful(self):
        page = Page()
        page.write(72, 200, "The best model of this invented test reaches a score of 28.4")
        width = pymupdf.get_text_length(
            "The best model of this invented test reaches a score of 28.4", "helv", SIZE
        )
        page.write(72 + width, 196, "1", size=6)
        page.write(72 + width + 6, 200, "points on the held-out part.")
        (passage,) = [p for p in read(page) if "best model" in p["text"]]
        (number,) = [n for n in passage["numbers"] if n["rects"] and "28.4" in n["text"]]
        assert number["doubtful"]

    def test_a_clear_number_stays_clear(self):
        page = Page()
        page.write(72, 200, "The best model of this invented test reaches a score of 23.75 points.")
        (passage,) = [p for p in read(page) if "best model" in p["text"]]
        assert [(n["text"], n["doubtful"]) for n in passage["numbers"]] == [("23.75", False)]


class TestTable:
    def test_the_fixture_table(self, fixture):
        (table,) = [passage["table"] for passage in fixture if passage["table"]]
        assert table["problem"] == ""
        columns = [(column["group"], column["name"]) for column in table["columns"]]
        assert columns[:2] == [("BLEU", "EN-DE"), ("BLEU", "EN-FR")]
        rows = {row["label"]: row for row in table["rows"]}
        assert [(c["column"], c["text"]) for c in rows["MarlNet [3]"]["cells"]] == [(0, "27.35")]
        base = {columns[c["column"]]: c["text"] for c in rows["Quillon (base)"]["cells"]}
        assert base["BLEU", "EN-DE"] == "27.53"
        assert base["Training cost (FLOPs)", "EN-DE"] == "3.2 · 10^17"

    @pytest.mark.parametrize("closed", [True, False])
    def test_a_table_under_its_caption(self, closed: bool):
        page = Page()
        page.write(100, 140, "Table 1: Invented scores.")
        bottom = page.table(150, MODELS, closed)
        page.write(72, bottom + 40, SENTENCE)
        table = only_table(page)
        assert table["problem"] == ""
        assert values(table)["Birch", "EN-DE"] == "22.4"
        assert len(values(table)) == 4

    def test_a_caption_between_two_tables_belongs_to_neither(self):
        page = Page()
        bottom = page.table(130, MODELS, closed=False)
        page.write(100, bottom + 20, "Table 1: Invented scores.")
        page.table(bottom + 40, OTHERS, closed=False)
        table = only_table(page)
        assert "entre deux tableaux" in table["problem"]
        assert table["rows"] == []

    def test_two_tables_each_under_its_caption(self):
        page = Page()
        page.write(100, 140, "Table 1: Invented scores.")
        bottom = page.table(150, MODELS)
        page.write(100, bottom + 20, "Table 2: Other invented scores.")
        page.table(bottom + 30, OTHERS)
        first, second = [passage["table"] for passage in read(page) if passage["table"]]
        assert values(first)["Alder", "EN-DE"] == "21.5"
        assert values(second)["Cedar", "EN-DE"] == "11.5"

    def test_an_empty_header_over_the_labels(self):
        page = Page()
        page.write(100, 140, "Table 1: Invented scores.")
        page.table(150, [("", *MODELS[0][1:]), *MODELS[1:]])
        table = only_table(page)
        assert values(table)["Alder", "EN-DE"] == "21.5"
        assert [column["name"] for column in table["columns"]] == ["EN-DE", "EN-FR"]

    def test_a_header_cut_by_a_rule_is_ambiguous(self):
        page = Page()
        page.write(100, 140, "Table 1: Invented scores.")
        page.rule(150)
        page.row(164, "Model", "BLEU", "Cost")
        page.rule(169)
        page.row(183, "name", "score", "hours")
        page.rule(188)
        page.row(202, "Alder", "21.5", "33.1")
        page.rule(207)
        table = only_table(page)
        assert table["problem"]
        assert table["rows"] == []

    def test_a_caption_never_takes_the_table_of_the_next_column(self):
        """Two tables side by side, each with one rule. The left rule is a little higher."""
        page = Page()
        for left, top, name, rows in (
            (60, 150, "Table 1: Left.", MODELS),
            (330, 154, "Table 2: Right.", OTHERS),
        ):
            xs = (left + 5, left + 90, left + 150)
            page.write(left, top, name)
            page.row(top + 20, *rows[0], xs=xs)
            page.rule(top + 25, left, left + 200)
            page.row(top + 39, *rows[1], xs=xs)
            page.row(top + 53, *rows[2], xs=xs)
        for passage in read(page):
            if passage["table"] and not passage["table"]["problem"]:
                own = "Alder" if "Left" in passage["text"] else "Cedar"
                assert passage["table"]["rows"][0]["label"] == own

    def test_a_row_cut_in_two_is_ambiguous(self):
        page = Page()
        page.write(100, 140, "Table 1: Invented scores.")
        page.table(150, [MODELS[0], ("Alder", "21.5", ""), ("", "", "33.1"), *OTHERS[1:]])
        table = only_table(page)
        # « 33.1 » may belong to the row above or to the row below: neither is trusted.
        assert set(values(table)) == {("Dogwood", "EN-DE"), ("Dogwood", "EN-FR")}

    def test_two_rows_with_the_same_name_are_ambiguous(self):
        page = Page()
        page.write(100, 140, "Table 1: Invented scores.")
        page.table(150, [*MODELS, ("Alder", "24.0", "35.0")])
        assert {label for label, _ in values(only_table(page))} == {"Birch"}

    def test_rules_without_a_caption_never_hide_the_text(self):
        """The rule under a running head and those of an algorithm once looked like one table."""
        page = Page()
        for y in (120, 200, 220):
            page.rule(y)
        page.write(105, 150, "A sentence printed between two rules must stay in the search.")
        page.write(105, 214, "Repeat the update of every node until the colours are stable.")
        texts = [passage["text"] for passage in read(page)]
        assert "A sentence printed between two rules must stay in the search." in texts

    def test_the_rule_under_a_running_head_is_not_a_table(self):
        page = Page()
        page.write(100, 36, "Published as a test paper")
        page.rule(39)
        page.write(105, 130, "A sentence printed over a table must stay in the search too.")
        bottom = page.table(200, [("Model", "Score"), ("Small", "12.5"), ("Large", "14.5")])
        page.write(100, bottom + 16, "Table 1: Scores invented for this test.")
        passages = read(page)
        assert any(p["text"].startswith("A sentence printed over") for p in passages)
        assert only_table(page)["rows"][0]["label"] == "Small"

    def test_a_sentence_that_starts_with_table_is_not_a_caption(self):
        page = Page()
        page.write(72, 140, "Table 1 compares invented models and every one of them is fictional.")
        assert not any(passage["table"] for passage in read(page))


def test_passages_are_kept_with_the_article(app: App, arxiv: FakeArxiv):
    article_id = app.run("2401.00001")["article_id"]
    passages = app.http.get(f"/api/articles/{article_id}/passages").json()
    assert found_in(passages, "repeated_text")["section"] == "1 Introduction"
    assert "arXiv:" not in " ".join(passage["text"] for passage in passages)
    assert app.http.get("/api/articles/99/passages").status_code == 404


class TestHiddenText:
    """A figure that nobody can see on the page must never become a proof."""

    SECRET = "The best score of all these systems is 99.9 in truth, on the same invented test."
    VISIBLE = "The model reaches a score of 28.4 on this invented test, printed for every reader."

    def text_of(self, page: Page) -> str:
        return " ".join(passage["text"] for passage in read(page))

    @pytest.mark.parametrize(
        "style",
        [
            {"render_mode": 3},
            {"fill_opacity": 0},
            {"color": (1, 1, 1)},
            {"color": (0.99, 0.99, 0.99)},
        ],
        ids=["mode", "opacity", "white", "almost white"],
    )
    def test_a_sentence_nobody_sees_is_left_out(self, style: dict):
        page = Page()
        page.write(72, 130, self.VISIBLE)
        page.page.insert_text((72, 190), self.SECRET, fontsize=10, **style)
        assert "28.4" in self.text_of(page)
        assert "99.9" not in self.text_of(page)

    def test_the_same_sentence_is_read_when_it_is_printed(self):
        page = Page()
        page.write(72, 190, self.SECRET)
        assert "99.9" in self.text_of(page)

    def test_a_hidden_number_inside_a_printed_line(self):
        page = Page()
        page.write(72, 130, self.VISIBLE)
        end = 72 + pymupdf.get_text_length(self.VISIBLE + " ", "helv", SIZE)
        page.page.insert_text((end, 130), "99.9", fontsize=SIZE, color=(1, 1, 1))
        assert "28.4" in self.text_of(page)
        assert "99.9" not in self.text_of(page)

    def test_a_sentence_under_a_white_rectangle(self):
        page = Page()
        page.write(72, 130, self.VISIBLE)
        page.write(72, 190, self.SECRET)
        page.page.draw_rect((60, 175, 500, 200), color=(1, 1, 1), fill=(1, 1, 1))
        assert "99.9" not in self.text_of(page)

    def test_white_on_a_dark_ground_and_light_grey_are_printed(self):
        page = Page()
        page.page.draw_rect((60, 115, 540, 140), color=(0, 0, 0.4), fill=(0, 0, 0.4))
        page.page.insert_text((72, 130), self.VISIBLE, fontsize=SIZE, color=(1, 1, 1))
        page.page.insert_text(
            (72, 190),
            "A note in grey gives the value 31.7 for the last of these systems, on this test.",
            fontsize=7,
            color=(0.7,) * 3,
        )
        assert "28.4" in self.text_of(page)
        assert "31.7" in self.text_of(page)

    @pytest.mark.parametrize("rotation", [90, 180, 270])
    def test_a_turned_page_keeps_its_text(self, rotation: int):
        page = Page()
        page.write(72, 130, self.VISIBLE)
        before = self.text_of(page)
        page.page.set_rotation(rotation)
        assert self.text_of(page) == before


def test_a_title_printed_right_above_its_paragraph_is_still_a_title():
    page = Page()
    page.write(72, 130, "The authors of this invented article")
    page.write(72, 160, "Abstract")
    page.write(72, 172, "The gate was measured on the invented trees of the first forest, and")
    page.write(72, 184, "the result was the same on the trees of the second one.")
    page.write(72, 196, "Discussion")
    page.write(72, 208, "The trees that were not measured may be different from the others.")
    found = [(passage["section"], passage["text"][:9]) for passage in read(page)]
    assert found[-2:] == [("Abstract", "The gate "), ("Discussion", "The trees")]


def test_an_abstract_that_is_not_recognised_never_hides_the_rest_of_the_article():
    pdf = pymupdf.open()
    for lines in (
        # A long line above keeps « Abstract » away from the titles.
        ["The gate was invented for this test, which has no title at all.", "Abstract."],
        ["The second page of the invented article describes the trees of the forest."],
        ["The third page of the invented article describes the leaves of the trees."],
    ):
        sheet = pdf.new_page()
        for n, line in enumerate(lines):
            sheet.insert_text((72, 100 + 12 * n), line)
    assert {passage.page for passage in read_passages(pdf)} == {3}


@pytest.mark.parametrize("word", ["background", "Introduction"])
def test_the_name_of_a_section_inside_a_sentence_does_not_cut_it(word: str):
    page = Page()
    page.write(72, 130, "The trees of the first forest are described in the appendix, and the")
    page.write(72, 142, word)
    page.write(72, 154, "of the picture was removed before the leaves were counted by hand.")
    assert f"the {word} of the picture" in read(page)[-1]["text"]


def test_a_figure_printed_after_the_references_is_still_read():
    page = Page()
    page.write(72, 130, "References", bold=True)
    page.write(72, 160, "A. Alder and B. Birch, Journal of Invented Trees 4, 12 (2011).")
    page.write(72, 200, "Figure 2: Height of the trees that were invented for this test.")
    assert [passage["kind"] for passage in read(page)] == ["paragraph", "reference", "caption"]
