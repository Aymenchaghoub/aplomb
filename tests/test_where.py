"""« Où est ce chiffre ? »: the places of a number, against invented PDF pages."""

from __future__ import annotations

import pymupdf
import pytest

from aplomb.where import MOST, NotOneNumberError, places
from tests.support.pages import SIZE, Page
from tests.test_control import (
    ambiguous_page,
    marked_page,
    passages_of,
    small_table,
    table_page,
    text_page,
)

TEXT = "The big model reaches 41.0 BLEU on English to French, and 90% of the runs end early."


def found(text: str, passages: list[dict]) -> list[tuple]:
    return [(p["value"], p["place"], p["problem"]) for p in places(text, passages)["places"]]


class TestTables:
    def test_a_number_is_found_in_its_cell_with_its_row_and_column(self):
        (place,) = places("41,8", table_page())["places"]
        assert place["value"] == "41.8"
        assert place["place"] == "Transformer (big), EN-FR"
        assert place["problem"] == "" and len(place["rects"]) == 1

    def test_an_ambiguous_table_gives_a_doubtful_place_that_is_never_framed(self):
        places_found = places("41,8", ambiguous_page())["places"]
        assert places_found
        assert all(p["problem"] and not p["rects"] and p["place"] is None for p in places_found)

    @pytest.mark.parametrize("typed", ["28,4", "28,41"])
    def test_a_number_with_a_glued_mark_is_doubtful_in_both_readings(self, typed):
        (place,) = places(typed, marked_page())["places"]
        assert place["problem"] == "Lecture douteuse" and not place["rects"]


class TestText:
    @pytest.mark.parametrize("typed", ["41", "41,0", "41.0", " 41,0 "])
    def test_a_number_is_found_by_its_value(self, typed):
        (place,) = places(typed, text_page(TEXT))["places"]
        assert place["value"] == "41.0" and place["sentence"].startswith("The big model")
        assert len(place["rects"]) == 1

    def test_a_unit_is_compared_when_it_is_given(self):
        page = text_page(TEXT)
        assert len(found("90 %", page)) == len(found("90", page)) == 1
        assert found("90 h", page) == []

    def test_another_number_with_the_same_digits_is_not_found(self):
        assert found("4,1", text_page(TEXT)) == found("410", text_page(TEXT)) == []

    def test_every_occurrence_has_its_own_place(self):
        page = text_page("We train for 12 hours. Then we train again for 12 hours on more data.")
        first, second = places("12", page)["places"]
        assert first["rects"] != second["rects"]

    def test_the_number_of_a_table_or_of_a_reference_does_not_count(self):
        page = text_page("Table 7 compares our models with the best earlier systems [7] of all.")
        assert found("7", page) == []


class TestReviewed:
    """Ways to frame another number, or to call a doubtful one sure, found by a review."""

    @pytest.mark.parametrize(
        ("typed", "read"), [("4,000", "4,000"), ("4 000", "4,000"), ("4", "4")]
    )
    def test_a_number_copied_from_the_article_is_not_read_as_a_french_decimal(self, typed, read):
        page = text_page("Alder has 4 layers and is trained for 4,000 steps overall.")
        assert [value for value, _, _ in found(typed, page)] == [read]

    def test_a_mark_glued_to_a_column_title_makes_its_cells_doubtful(self):
        page = Page()
        page.write(100, 140, "Table 1: Results.")
        page.rule(150)
        page.row(164, "Model", "Beam 4")
        page.write(220 + pymupdf.get_text_length("Beam 4", "helv", SIZE), 160, "1", size=6)
        page.row(164, "", "", "Beam 8")
        page.rule(169)
        page.row(183, "Alder", "28.4", "29.1")
        page.row(197, "Birch", "26.4", "27.1")
        page.rule(202)
        table = [passage for passage in passages_of(page) if passage["table"]]
        (doubtful,), (sure,) = (places(typed, table)["places"] for typed in ("28,4", "29,1"))
        assert doubtful["problem"] and doubtful["place"] is None and not doubtful["rects"]
        assert sure["place"] == "Alder, Beam 8"
        # The title itself is doubtful too, for both of its readings.
        for typed in ("41", "4"):
            assert [p for _, _, p in found(typed, table)] == ["Lecture douteuse"]
        assert [p for _, _, p in found("8", table)] == [""]

    def test_a_title_with_another_unit_is_not_the_number(self):
        table = small_table("Table 1: Results.", "8 layers", "Alder|5", "Birch|6")
        assert found("8 h", table) == []
        assert len(found("8", table)) == 1

    def test_a_doubtful_reading_is_listed_beside_a_sure_one(self):
        page = Page()
        text = "The best score of Alder is 28.4 here, and the best score of Birch is 28.4"
        page.write(72, 200, text, size=8)
        page.write(72 + pymupdf.get_text_length(text, "helv", 8), 197, "1", size=5)
        assert [p for _, _, p in found("28,4", passages_of(page)[-1:])] == ["", "Lecture douteuse"]

    def test_a_cell_with_two_numbers_or_a_loose_sign_is_not_sure(self):
        table = small_table("Table 1: Results.", "Score", "Alder|8 / 10", "Birch|- 8", "Cedar|8")
        assert [bool(problem) for _, _, problem in found("8", table)] == [True, True, False]

    @pytest.mark.parametrize("typed", ["-8", "- 8", "− 8", " – 8 "])
    def test_a_sign_is_never_dropped(self, typed):
        table = small_table("Table 1: Results.", "Score", "Alder|-8", "Birch|8")
        assert [value for value, _, _ in found(typed, table)] == ["-8"]

    @pytest.mark.parametrize("typed", ["41,8 ‰", "± 8", "> 8", "8 / 10", "8 + 2"])
    def test_a_sign_it_cannot_read_is_refused(self, typed):
        with pytest.raises(NotOneNumberError):
            places(typed, [])

    def test_a_percentage_is_not_a_count(self):
        page = text_page("Alder has 90 layers and is trained with 90% dropout in this experiment.")
        assert [value for value, _, _ in found("90 %", page)] == ["90%"]

    def test_the_number_of_a_label_is_found(self):
        table = small_table("Table 1: Results.", "Score", "6 layers|27.1", "12 layers|28.4")
        assert [value for value, _, _ in found("12", table)] == ["12 layers"]


class TestQuestion:
    @pytest.mark.parametrize("typed", ["", "score", "41,8 et 41,0", "score de 41,8", "[18]"])
    def test_one_number_is_asked_for(self, typed):
        with pytest.raises(NotOneNumberError):
            places(typed, table_page())

    def test_a_long_list_is_cut_but_counted(self):
        result = places("12", text_page("We use 12 layers here for our model.") * (MOST + 5))
        assert len(result["places"]) == MOST and result["total"] == MOST + 5
