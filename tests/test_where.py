"""« Où est ce chiffre ? »: the places of a number, against invented PDF pages."""

from __future__ import annotations

import pytest

from aplomb.where import MOST, NotOneNumberError, places
from tests.test_control import ambiguous_page, marked_page, table_page, text_page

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


class TestQuestion:
    @pytest.mark.parametrize("typed", ["", "score", "41,8 et 41,0", "score de 41,8", "[18]"])
    def test_one_number_is_asked_for(self, typed):
        with pytest.raises(NotOneNumberError):
            places(typed, table_page())

    def test_a_long_list_is_cut_but_counted(self):
        result = places("12", text_page("We use 12 layers here for our model.") * (MOST + 5))
        assert len(result["places"]) == MOST and result["total"] == MOST + 5
