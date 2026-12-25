"""What the control lets through. Recorded outputs of a writer, against invented PDF pages.

These tests are about the control, not about any model. Names and scores are invented, except the
error of the audit, which attributed the score of ByteNet to the Transformer (ADR 0004).
"""

from __future__ import annotations

import pymupdf
import pytest

from aplomb.answer import assemble
from aplomb.control import NOT_IN_PASSAGE, NOT_IN_TABLE, Checked, Claim, check, other_value
from aplomb.pdf.passages import read_passages
from tests.support.pages import SIZE, Page

ROWS = [
    ("Model", "EN-DE", "EN-FR"),
    ("ByteNet [18]", "23.75", ""),
    ("Transformer (base)", "27.3", "38.1"),
    ("Transformer (big)", "28.4", "41.8"),
]


@pytest.fixture(autouse=True)
def small_glyph_heights():
    pymupdf.TOOLS.set_small_glyph_heights(True)


def passages_of(page: Page) -> list[dict]:
    return [passage.as_dict() for passage in read_passages(page.pdf)]


def table_page(caption: str = "Table 2: BLEU scores.", rows: list = ROWS) -> list[dict]:
    page = Page()
    page.write(100, 140, caption)
    page.table(150, rows)
    return [passage for passage in passages_of(page) if passage["table"]]


def ambiguous_page() -> list[dict]:
    """A rule cuts the header: nothing says where it ends."""
    page = Page()
    page.write(100, 140, "Table 2: BLEU scores.")
    page.rule(150)
    page.row(164, "Model", "BLEU", "BLEU")
    page.rule(169)
    page.row(183, "", "EN-DE", "EN-FR")
    page.rule(188)
    for i, row in enumerate(ROWS[1:]):
        page.row(202 + 14 * i, *row)
    page.rule(236)
    return [passage for passage in passages_of(page) if passage["table"]]


def marked_page() -> list[dict]:
    """The best score is followed by a small raised 1, the call of a note."""
    page = Page()
    page.write(100, 140, "Table 2: BLEU scores.")
    page.rule(150)
    page.row(164, *ROWS[0])
    page.rule(169)
    page.row(183, *ROWS[1])
    page.row(197, "Transformer (big)", "28.4")
    page.write(220 + pymupdf.get_text_length("28.4", "helv", SIZE), 193, "1", size=6)
    page.row(197, "", "", "41.8")
    page.rule(202)
    return [passage for passage in passages_of(page) if passage["table"]]


def text_page(text: str) -> list[dict]:
    page = Page()
    page.write(72, 200, text, size=8)
    passages = passages_of(page)[-1:]
    assert passages[0]["text"][:12] == text[:12], "too short to be a passage"
    return passages


def table_claim(sentence: str, row: str, column: str, value: str, **more) -> Claim:
    return Claim(sentence, 1, row=row, column=column, value=value, **more)


class TestTable:
    def test_the_right_cell_is_found(self):
        claim = table_claim(
            "Le Transformer (big) obtient un score BLEU de 28,4 en anglais-allemand.",
            "Transformer (big)",
            "EN-DE",
            "28,4",
        )
        result = check(claim, table_page())
        assert result.status == "table"
        assert result.provenance["row"] == "Transformer (big)"
        assert result.provenance["column"] == "EN-DE"
        assert result.provenance["table"] == "Tableau 2"
        assert result.provenance["page"] == 1
        assert result.provenance["unit_is_missing"]
        assert len(result.rects) == 1

    def test_the_error_of_the_audit_is_withdrawn(self):
        """23.75 is in the table, but it is the score of ByteNet."""
        claim = table_claim(
            "Le Transformer (big) obtient 23,75.", "Transformer (big)", "EN-DE", "23.75"
        )
        assert check(claim, table_page()).status == "withdrawn"

    def test_a_right_cell_does_not_hide_a_wrong_sentence(self):
        claim = table_claim("Le Transformer (big) obtient 23,75.", "ByteNet", "EN-DE", "23,75")
        assert check(claim, table_page()).status == "withdrawn"
        claim = table_claim(
            "Le Transformer (big) obtient 41,8 en anglais-allemand.",
            "Transformer (big)",
            "EN-FR",
            "41,8",
        )
        assert check(claim, table_page()).status == "withdrawn"

    def test_the_type_is_decided_by_the_code(self):
        """The writer says nothing about the table: the figure still goes through its check."""
        claim = Claim("Le Transformer (big) obtient 23,75.", 1)
        assert check(claim, table_page()).status == "withdrawn"

    @pytest.mark.parametrize(
        ("row", "column", "value"),
        [
            ("Transformer (huge)", "EN-DE", "28,4"),
            ("Transformer (big)", "EN-RO", "28,4"),
            ("Transformer (big)", "EN-DE", "28,5"),
            ("Transformer (big)", "EN-DE", "28"),
            ("ByteNet", "EN-FR", "23,75"),
        ],
    )
    def test_any_difference_withdraws_the_claim(self, row: str, column: str, value: str):
        claim = table_claim(f"Ce modèle obtient {value}.", row, column, value)
        assert check(claim, table_page()).status == "withdrawn"

    def test_a_computed_figure_is_withdrawn(self):
        claim = table_claim(
            "Le grand modèle dépasse le petit de 1,1 point.", "Transformer (big)", "EN-DE", "1,1"
        )
        assert check(claim, table_page()).status == "withdrawn"

    def test_a_second_figure_must_come_from_the_table_too(self):
        claim = table_claim(
            "Entraîné 9 jours, il obtient 28,4.", "Transformer (big)", "EN-DE", "28,4"
        )
        assert check(claim, table_page()).status == "withdrawn"

    def test_an_ambiguous_table_shows_no_figure(self):
        passages = ambiguous_page()
        assert passages[0]["table"]["problem"]
        claim = table_claim(
            "Le Transformer (big) obtient 23,75.", "Transformer (big)", "EN-DE", "23,75"
        )
        result = check(claim, passages)
        assert result.status == "uncheckable"
        assert result.message == NOT_IN_TABLE
        assert "23" not in f"{result.sentence}{result.message}{result.provenance}"

    def test_an_absent_value_is_withdrawn_even_in_an_ambiguous_table(self):
        claim = table_claim("Il obtient 30,2.", "Transformer (big)", "EN-DE", "30,2")
        assert check(claim, ambiguous_page()).status == "withdrawn"

    @pytest.mark.parametrize(
        ("value", "status"),
        [("28,4", "uncheckable"), ("28,41", "uncheckable"), ("30,2", "withdrawn")],
    )
    def test_a_note_mark_glued_to_a_score(self, value: str, status: str):
        passages = marked_page()
        assert not passages[0]["table"]["problem"]
        claim = table_claim(f"Il obtient {value}.", "Transformer (big)", "EN-DE", value)
        assert check(claim, passages).status == status

    def test_a_forgotten_column_is_found_when_the_row_settles_it(self):
        sentence = "Le Transformer (big) obtient 28,4."
        result = check(table_claim(sentence, "Transformer (big)", "", "28,4"), table_page())
        assert (result.status, result.provenance["column"]) == ("table", "EN-DE")
        sentence = "Le Transformer (big) obtient 28,4 en anglais-français."
        result = check(table_claim(sentence, "Transformer (big)", "", "28,4"), table_page())
        assert result.status == "withdrawn"
        twice = [ROWS[0], ("Transformer (big)", "28.4", "28.4"), ROWS[1]]
        result = check(
            table_claim("Il obtient 28,4.", "Transformer (big)", "", "28,4"), table_page(rows=twice)
        )
        assert result.status == "withdrawn"


class TestUnits:
    ROWS = (
        ("Model", "Memory", "Accuracy (%)"),
        ("Alder", "21 GB", "66.0"),
        ("Birch", "41 GB", "71.5"),
    )

    def claim(self, sentence: str, column: str, value: str):
        passages = table_page("Table 1: Invented costs.", list(self.ROWS))
        return check(table_claim(sentence, "Alder", column, value), passages)

    def test_the_same_unit(self):
        assert self.claim("Alder occupe 21 Go.", "Memory", "21").status == "table"
        assert self.claim("Alder atteint 66 %.", "Accuracy (%)", "66").status == "table"

    def test_another_unit_is_withdrawn(self):
        assert self.claim("Alder occupe 21 Mo.", "Memory", "21").status == "withdrawn"

    def test_a_forgotten_unit_is_given_by_the_table(self):
        result = self.claim("Alder atteint 66.", "Accuracy (%)", "66")
        assert (result.provenance["unit"], result.provenance["unit_from"]) == ("%", "header")

    def test_the_unit_of_the_caption(self):
        passages = table_page("Table 2: Accuracy (in percent).")
        claim = table_claim("Il atteint 28,4 %.", "Transformer (big)", "EN-DE", "28,4")
        assert check(claim, passages).provenance["unit_from"] == "caption"

    def test_a_unit_the_table_does_not_give_is_withdrawn(self):
        claim = table_claim("Il atteint 28,4 %.", "Transformer (big)", "EN-DE", "28,4")
        assert check(claim, table_page()).status == "withdrawn"


class TestText:
    TEXT = "We trained Alder on 8 GPUs for 3.5 days, with two heads and one layer."

    def status(self, sentence: str, text: str = TEXT) -> str:
        return check(Claim(sentence, 1), text_page(text)).status

    def test_figures_of_the_passage(self):
        assert self.status("Alder est entraîné 3,5 jours sur huit GPU.") == "text"
        assert self.status("Alder a deux têtes.") == "text"

    @pytest.mark.parametrize(
        "sentence",
        [
            "Alder est entraîné 3,6 jours.",
            "Alder est entraîné 3,5 heures.",
            "Alder est entraîné 3,5 jours sur 16 GPU.",
            "Alder dépasse GPT-4.",
            "Le tableau 3 montre qu’Alder a deux têtes.",
            "Alder est entraîné moins de 3,5 jours.",
        ],
    )
    def test_anything_else_is_withdrawn(self, sentence: str):
        assert self.status(sentence) == "withdrawn"

    def test_a_sentence_without_figure_stays_to_be_checked(self):
        assert self.status("Alder est entraîné sur plusieurs cartes.") == "to_check"
        assert self.status("Alder a une couche.") == "to_check"

    def test_one_written_as_a_digit_stays_to_be_checked(self):
        assert self.status("Alder a 1 couche.") == "to_check"

    def test_a_citation_or_a_place_never_supports_a_figure(self):
        text = "Birch [28] is described in Section 6 and in Oak et al. (2017)."
        assert self.status("Birch obtient 28.", text) == "withdrawn"
        assert self.status("Birch a 6 couches.", text) == "withdrawn"
        assert self.status("Birch a 2017 exemples.", text) == "withdrawn"

    def test_a_doubtful_figure_is_not_shown(self):
        page = Page()
        text = "The best model of this invented test reaches a score of 28.4"
        page.write(72, 200, text)
        width = pymupdf.get_text_length(text, "helv", SIZE)
        page.write(72 + width, 196, "1", size=6)
        page.write(72 + width + 6, 200, "points on the held-out part.")
        passages = [p for p in passages_of(page) if "best model" in p["text"]]
        for value in ("28,4", "28,41"):
            result = check(Claim(f"Le modèle obtient {value}.", 1), passages)
            assert (result.status, result.message) == ("uncheckable", NOT_IN_PASSAGE)
            assert result.sentence == ""
        assert check(Claim("Le modèle obtient 30,2.", 1), passages).status == "withdrawn"

    def test_the_place_is_given_when_the_figure_is_printed_once(self):
        passages = text_page(self.TEXT)
        result = check(Claim("Alder est entraîné 3,5 jours.", 1), passages)
        assert len(result.rects) == 1
        assert result.place_is_sure


class TestSentence:
    @pytest.mark.parametrize(
        "sentence",
        [
            "",
            "Voir https://example.org pour la suite.",
            "<b>Alder</b> est rapide.",
            "Alder est rapide. " * 40,
            "The model is faster than the others.",
        ],
    )
    def test_what_is_not_a_plain_sentence_is_withdrawn(self, sentence: str):
        assert check(Claim(sentence, 1), text_page(TestText.TEXT)).status == "withdrawn"

    def test_bold_marks_are_removed_not_shown(self):
        checked = check(Claim("Alder est **rapide** et *simple*.", 1), text_page(TestText.TEXT))
        assert (checked.status, checked.sentence) == ("to_check", "Alder est rapide et simple.")

    @pytest.mark.parametrize("passage", [0, 2, -1])
    def test_a_passage_that_was_not_given(self, passage: int):
        claim = Claim("Alder est rapide.", passage)
        assert check(claim, text_page(TestText.TEXT)).status == "withdrawn"


class TestTwoValues:
    """The case of the protocol: 41.8 in table 2, 41.0 in the text, for the same model."""

    CLAIM = Claim("Il obtient 41,8.", 1, row="Transformer (big)", column="EN-FR", value="41,8")

    def other(self, sentence: str, claim: Claim = CLAIM) -> str | None:
        (table,) = table_page()
        found = other_value(claim, table, [table, *text_page(sentence)])
        return found and found["value"]

    def test_the_same_model_measure_and_condition(self):
        sentence = (
            "On English-to-French, our big model achieves a BLEU score of 41.0 at a low cost."
        )
        assert self.other(sentence) == "41.0"

    @pytest.mark.parametrize(
        "sentence",
        [
            "On English-to-French, our big model achieves a BLEU score of 41.8 at a low cost.",
            "On English-to-German, our big model achieves a BLEU score of 28.0 at a low cost.",
            "On English-to-French, our base model achieves a BLEU score of 41.0 at a low cost.",
            "On English-to-French, an ensemble of our big model has a BLEU score of 42.0 here.",
            "On English-to-French, our big model trains in 12 hours, for a BLEU score near it.",
            "On English-to-French, our big model and ByteNet reach a BLEU score of 41.0 here.",
            "On English-to-French, the big model of others has a BLEU score of 41.0 in here.",
        ],
    )
    def test_anything_else_is_not_another_value(self, sentence: str):
        assert self.other(sentence) is None

    def test_a_forgotten_row_and_column_still_show_both_values(self):
        (table,) = table_page()
        (text,) = text_page("On English-to-French, our big model has a BLEU score of 41.0 today.")
        table["id"], text["id"] = 1, 2
        claim = Claim("Le grand Transformer obtient un score de 41,8.", 1)
        answer, _ = assemble("", [claim], "aucune", "", [table], [table, text])
        (shown,) = answer["claims"]
        assert (shown["status"], shown["other"]["value"]) == ("two_values", "41.0")

    def test_the_value_of_the_text_shows_the_one_of_the_table(self):
        (table,) = table_page()
        (text,) = text_page("On English-to-French, our big model has a BLEU score of 41.0 today.")
        (abstract,) = text_page("We propose a new architecture, the Transformer, without any LSTM.")
        table["id"], text["id"], abstract["id"] = 1, 2, 3
        article = [table, text, abstract]
        for sentence, status in (
            ("Le LSTM (big) obtient 41,0 de l’anglais au français.", None),
            ("Le Transformer (big) obtient 41,0 de l’anglais au français.", "two_values"),
            ("Le score obtenu est de 41,0.", "two_values"),
            ("Le Transformer (base) obtient 41,0.", None),
            ("Le modèle obtient 41,0 de l’anglais à l’allemand.", None),
        ):
            answer, _ = assemble("", [Claim(sentence, 1)], "aucune", "", [text], article)
            assert [one["status"] for one in answer["claims"]] == [status] * bool(status), sentence
            for shown in answer["claims"]:
                other = shown["other"]
                assert (other["claimed"], other["value"]) == ("41.0", "41.8")
                assert (other["table"], other["place"]) == ("Tableau 2", "Transformer (big), EN-FR")

    def test_a_cost_is_never_compared_with_a_score(self):
        (table,) = grouped_page()
        assert [c["group"] for c in table["table"]["columns"]] == ["BLEU", "Cost"]
        text = text_page("On English-to-French, our big model achieves a BLEU score of 41.0 now.")
        for group, other in (("BLEU", True), ("Cost", False)):
            claim = Claim("", 1, row="Transformer (big)", column="EN-FR", group=group)
            assert bool(other_value(claim, table, text)) is other


class TestNeighbouringRows:
    """Seen with a real model: the figure of one row, said of the ensemble printed below it."""

    def checked(self, sentence: str, row: str, value: str) -> Checked:
        page = Page()
        page.write(100, 140, "Table 2: BLEU scores.")
        page.rule(150)
        page.row(164, "Model", "EN-DE", "EN-FR")
        page.rule(170)
        page.row(184, "Relay + RL", "24.6", "39.92")
        page.row(198, "Relay + RL Ensemble", "26.30", "41.16")
        page.row(212, "Transformer (base)", "27.3", "38.1")
        page.row(226, "Transformer (big)", "28.4", "41.8")
        page.rule(231)
        (table,) = [passage for passage in passages_of(page) if passage["table"]]
        return check(Claim(sentence, 1, row=row, column="EN-FR", value=value), [table])

    @pytest.mark.parametrize(
        ("sentence", "row", "value"),
        [
            ("L’ensemble Relay obtient un score de 39,92.", "Relay + RL", "39,92"),
            ("Le modèle Relay + RL obtient un score de 41,16.", "Relay + RL Ensemble", "41,16"),
            ("Le grand Transformer obtient un score de 38,1.", "Transformer (base)", "38,1"),
        ],
    )
    def test_a_word_of_the_other_row_withdraws_the_claim(self, sentence, row, value):
        assert self.checked(sentence, row, value).status == "withdrawn"

    @pytest.mark.parametrize(
        ("sentence", "row", "value"),
        [
            ("Relay + RL obtient un score de 39,92.", "Relay + RL", "39,92"),
            ("L’ensemble Relay + RL obtient un score de 41,16.", "Relay + RL Ensemble", "41,16"),
            ("Sur cet ensemble de données, Relay obtient 39,92.", "Relay + RL", "39,92"),
            ("Le grand Transformer obtient un score de 41,8.", "Transformer (big)", "41,8"),
        ],
    )
    def test_the_right_row_is_kept(self, sentence, row, value):
        assert self.checked(sentence, row, value).status == "table"

    @pytest.mark.parametrize(
        ("sentence", "value", "row"),
        [
            ("Le grand Transformer obtient un score de 41,8.", "41,8", "Transformer (big)"),
            ("Le modèle de base obtient un score de 38,1.", "38,1", "Transformer (base)"),
            ("L’ensemble Relay obtient un score de 41,16.", "41,16", "Relay + RL Ensemble"),
        ],
    )
    def test_a_forgotten_row_is_found_when_the_sentence_names_it(self, sentence, value, row):
        checked = self.checked(sentence, "", value)
        assert (checked.status, checked.provenance.get("row")) == ("table", row)

    @pytest.mark.parametrize(
        ("sentence", "value"),
        [
            ("Le meilleur modèle obtient un score de 41,8.", "41,8"),
            ("Le grand Transformer obtient un score de 38,1.", "38,1"),
            ("Le Transformer obtient un score de 39,92.", "39,92"),
            ("L’ensemble Relay obtient un score de 39,92.", "39,92"),
        ],
    )
    def test_a_forgotten_row_is_never_guessed(self, sentence, value):
        assert self.checked(sentence, "", value).status == "withdrawn"


@pytest.mark.parametrize(
    "sentence",
    ["abstention", "La question ne précise pas le modèle.", "Le passage 2 ne donne aucun score."],
)
def test_a_remark_of_the_model_is_not_a_claim(sentence: str):
    (table,) = table_page()
    assert check(Claim(sentence, 1), [table]).status == "withdrawn"


def grouped_page() -> list[dict]:
    """Two groups of columns, and the same name of column under each."""
    page = Page()
    page.write(100, 140, "Table 2: BLEU scores.")
    page.rule(150)
    page.write(220, 164, "BLEU")
    page.write(300, 164, "Cost")
    page.rule(167, 215, 260)
    page.rule(167, 295, 340)
    page.row(178, "Model", "EN-FR", "EN-FR")
    page.rule(183)
    page.row(197, "Transformer (base)", "38.1", "3.3")
    page.row(211, "Transformer (big)", "41.8", "2.3")
    page.rule(216)
    return [passage for passage in passages_of(page) if passage["table"]]


class TestReviewed:
    """False or misplaced figures that an outside review got through the first control."""

    @pytest.mark.parametrize(
        "sentence",
        [
            "Le grand Transformer obtient 23,75 de l’anglais au français.",
            "Le grand Transformer obtient un score de 23,75.",
            "ByteNet obtient 23,75 de l’anglais au français.",
            "ByteNet obtient 23,75 en français.",
            "ByteNet obtient 23,75 de l’allemand à l’anglais.",
        ],
    )
    def test_the_words_of_the_sentence_against_the_announced_cell(self, sentence):
        claim = table_claim(sentence, "ByteNet", "EN-DE", "23.75")
        assert check(claim, table_page()).status == "withdrawn"

    @pytest.mark.parametrize(
        "sentence",
        [
            "ByteNet obtient 23,75 de l’anglais à l’allemand.",
            "ByteNet obtient 23,75 en traduction vers l’allemand.",
            "ByteNet obtient un score BLEU de 23,75.",
        ],
    )
    def test_the_right_languages_are_kept(self, sentence):
        claim = table_claim(sentence, "ByteNet", "EN-DE", "23.75")
        assert check(claim, table_page()).status == "table"

    @pytest.mark.parametrize(
        ("sentence", "group", "column"),
        [
            ("Le coût du Transformer (big) est de 41,8.", "Cost", ""),
            ("Le coût du Transformer (big) est de 41,8.", "", ""),
            ("Le coût du Transformer (big) est de 41,8.", "BLEU", "EN-FR"),
            ("Le Transformer (big) obtient 41,8.", "Cost", ""),
        ],
    )
    def test_the_announced_group_is_never_ignored(self, sentence, group, column):
        claim = table_claim(sentence, "Transformer (big)", column, "41.8", group=group)
        assert check(claim, grouped_page()).status == "withdrawn"

    def test_the_right_group_settles_a_forgotten_column(self):
        claim = table_claim(
            "Le coût du Transformer (big) est de 2,3.", "Transformer (big)", "", "2.3", group="Cost"
        )
        assert check(claim, grouped_page()).provenance["group"] == "Cost"

    @pytest.mark.parametrize("unit", ["mégaoctets", "Mo", "téraoctets", "kilowatts", "Gbit"])
    def test_a_wrong_unit_is_not_a_forgotten_one(self, unit):
        rows = [("Model", "Memory"), ("Alder", "21 GB"), ("Birch", "41 GB")]
        claim = table_claim(f"Alder occupe 21 {unit}.", "Alder", "Memory", "21 GB")
        passages = table_page("Table 1: Invented costs.", rows)
        assert check(claim, passages).status == "withdrawn"

    @pytest.mark.parametrize(
        "sentence",
        [
            "L’entraînement dure 4h30 sur 8 GPU.",
            "Une étape prend 100µs sur 8 GPU.",
            "Une étape prend 100 µs sur 8 GPU.",
            "La 6e couche tourne sur 8 GPU.",
        ],
    )
    def test_every_digit_of_the_sentence_is_accounted_for(self, sentence):
        passages = text_page("We trained Alder on 8 GPUs for 3.5 days, with two heads, one layer.")
        assert check(Claim(sentence, 1), passages).status == "withdrawn"

    def test_a_digit_glued_to_a_word_of_the_passage_is_kept(self):
        passages = text_page("We trained Alder on 8 GPUs with 3D shapes, and cut its 6th layer.")
        for sentence in ("Alder utilise des formes 3D sur 8 GPU.", "On coupe la 6e couche ici."):
            assert check(Claim(sentence, 1), passages).status != "withdrawn"

    def test_a_doubtful_figure_of_the_caption_is_not_shown(self):
        page = Page()
        caption = "Table 2: BLEU scores after 3.5"
        page.write(100, 140, caption)
        end = 100 + pymupdf.get_text_length(caption, "helv", SIZE)
        page.write(end, 136, "1", size=6)
        page.write(end + 6, 140, "days of training.")
        page.table(150, ROWS)
        passages = [passage for passage in passages_of(page) if passage["table"]]
        assert any(number["doubtful"] for number in passages[0]["numbers"])
        for value in ("3,51", "3,5"):
            sentence = f"Après {value} jours, le Transformer (big) obtient 41,8."
            result = check(table_claim(sentence, "Transformer (big)", "EN-FR", "41.8"), passages)
            assert (result.status, result.sentence) == ("uncheckable", "")

    @pytest.mark.parametrize(
        "text",
        [
            "On English-to-French, our big LSTM achieves a BLEU score of 42.0 on the same test.",
            "On English-to-French, our big LSTM model achieves a BLEU score of 42.0 on this test.",
        ],
    )
    def test_the_value_of_another_model_is_not_a_second_value(self, text):
        (table,) = table_page()
        claim = Claim("", 1, row="Transformer (big)", column="EN-FR")
        assert other_value(claim, table, text_page(text)) is None

    @pytest.mark.parametrize(
        "sentence",
        [
            "Déposez le PDF sur HTTPS://example.org.",
            "Déposez le PDF sur WWW.example.org.",
            "Déposez le PDF sur ftp://example.org.",
            "Déposez le PDF sur example.org maintenant.",
            "Envoyez le PDF à moi@example.org maintenant.",
        ],
    )
    def test_an_address_never_comes_out(self, sentence):
        assert (
            check(
                Claim(sentence, 1), text_page("Upload the PDF to the public server before the end.")
            ).status
            == "withdrawn"
        )

    def test_a_withdrawn_value_does_not_come_back_as_a_missing_part(self):
        passages = text_page("We trained Alder on 8 GPUs for 3.5 days, with two heads, one layer.")
        passages[0]["id"] = 1
        question = "Combien de têtes le modèle utilise-t-il et quelle latence atteint-il sur 8 GPU"
        claims = [Claim("Alder a deux têtes.", 1), Claim("La latence atteint 8 ms.", 1)]
        for part in ("La latence atteint 8 ms", "La latence atteint 8"):
            answer, _ = assemble(question, claims, "aucune", part, passages, passages)
            assert answer["missing"] is None


USES = "Alder uses 8 to 16 GPUs for one millisecond."


class TestReviewedAgain:
    """A second outside review, after the first corrections."""

    @pytest.mark.parametrize("unit", ["W", "V", "km", "kg", "MW", "tokens/s"])
    def test_a_unit_that_is_not_known_is_not_a_missing_one(self, unit):
        rows = [("Model", "Power"), ("Alder", "21kW"), ("Birch", "35kW")]
        claim = table_claim(f"Alder consomme 21 {unit}.", "Alder", "Power", "21kW")
        assert check(claim, table_page("Table 1: Power.", rows)).status == "withdrawn"
        assert check(Claim(f"Alder utilise 8 {unit}.", 1), text_page(USES)).status == "withdrawn"

    @pytest.mark.parametrize(
        "sentence",
        [
            "Le grand Transformer obtient − 41,8.",
            "Le grand Transformer obtient moins 41,8.",
            "Le grand Transformer obtient 41,8 en anglais à partir du français.",
            "Le grand Transformer obtient 41,8 vers l’anglais depuis le français.",
            "Le grand Transformer dépasse 41,8.",
            "Le grand Transformer n’atteint pas 41,8.",
            "Le grand Transformer ne fait jamais mieux que 41,8.",
            "Le grand Transformer reste en dessous de 41,8.",
            "Le grand Transformer fait gagner 41,8 points.",
            "Le grand LSTM obtient 41,8.",
        ],
    )
    def test_a_sentence_that_says_something_else_of_the_cell(self, sentence):
        assert check(Claim(sentence, 1), table_page()).status == "withdrawn"

    @pytest.mark.parametrize(
        "sentence",
        [
            "Le grand Transformer obtient 41,8 en français à partir de l’anglais.",
            "Le grand Transformer obtient 41,8 de l’anglais vers le français.",
            "Le grand Transformer obtient 41,8 vers le français depuis l’anglais.",
            "En traduction anglais-français, le grand Transformer obtient 41,8 BLEU.",
        ],
    )
    def test_other_right_ways_to_say_it(self, sentence):
        assert check(Claim(sentence, 1), table_page()).status == "table"

    def test_a_verb_names_the_measure_too(self):
        claim = Claim("Le Transformer (big) coûte 41,8.", 1)
        assert check(claim, grouped_page()).status == "withdrawn"

    @pytest.mark.parametrize(
        "text",
        [
            "Unlike our model, our big LSTM has a BLEU score of 41.0 on English-to-French.",
            "Unlike our Transformer, the big LSTM has a BLEU score of 41.0 on English-to-French.",
            "When trained on half of English-to-French, our big model has a BLEU score of 41.0.",
            "On English-to-French, our big model has a BLEU score of 41.0 on the validation set.",
            "On English-to-French, our big model never has a BLEU score of 41.0 in our tests.",
        ],
    )
    def test_two_values_that_cannot_be_compared(self, text):
        (table,) = table_page()
        (source,) = text_page(text)
        table["id"], source["id"] = 1, 2
        for sentence, cited in (
            ("Le grand Transformer obtient 41,8.", table),
            ("Le score obtenu est de 41,0.", source),
        ):
            claims = [Claim(sentence, 1)]
            answer, _ = assemble("", claims, "aucune", "", [cited], [table, source])
            assert [one["status"] for one in answer["claims"]] != ["two_values"], text

    def test_the_sentence_names_the_model_of_the_two_values(self):
        (table,) = table_page()
        (text,) = text_page("On English-to-French, our big model has a BLEU score of 41.0 today.")
        table["id"], text["id"] = 1, 2
        claims = [Claim("Le grand LSTM obtient un score BLEU de 41,0.", 1)]
        answer, _ = assemble("", claims, "aucune", "", [text], [table, text])
        assert [one["status"] for one in answer["claims"]] != ["two_values"]

    @pytest.mark.parametrize(
        "sentence",
        [
            "Alder utilise entre deux et six GPU.",
            "Alder utilise deux ou trois GPU.",
            "Alder utilise 8 GPU pendant ½ ms.",
            "Alder utilise 8² GPU.",
            "Alder utilise 8 GPU la moitié du temps.",
            "Alder utilise une douzaine de GPU.",
            "Alder utilise le double de GPU.",
            "La 2e couche est active.",
            "La deuxième couche est active.",
            "Le modèle occupe 8 To.",
            "Alder n’utilise pas 8 GPU.",
        ],
    )
    def test_no_absent_value_whatever_its_writing(self, sentence):
        assert check(Claim(sentence, 1), text_page(USES)).status == "withdrawn"

    def test_a_range_has_no_unit(self):
        result = check(Claim("Alder utilise de 8 à 16 GPU.", 1), text_page(USES))
        assert (result.status, result.provenance.get("unit")) == ("text", None)

    @pytest.mark.parametrize(
        ("text", "sentence"),
        [
            ("The average throughput of Alder is 21 Gbps.", "Le débit atteint 21 Gbit/s."),
            ("The Recall@10 of Alder reaches 0.85 here.", "Le Recall@10 d’Alder atteint 0,85."),
            ("Alder never uses more than 8 GPUs at once.", "Alder n’utilise jamais plus de 8 GPU."),
            ("Half of the 8 GPUs are idle in this case.", "La moitié des 8 GPU est inactive."),
            ("The second layer uses 8 GPUs in this case.", "La 2e couche utilise 8 GPU."),
            ("Alder uses eighty-one of the GPUs for this.", "Alder utilise quatre-vingt-un GPU."),
            ("Alder uses 71 GPUs, then 21 of them only.", "Alder passe de soixante et onze à 21."),
        ],
    )
    def test_right_sentences_that_a_correction_could_break(self, text, sentence):
        assert check(Claim(sentence, 1), text_page(text)).status == "text"

    def test_a_fraction_does_not_come_back_as_a_missing_part(self):
        passages = text_page(USES)
        passages[0]["id"] = 1
        question = "Combien de GPU utilise Alder et quelle latence atteint-il ?"
        claims = [Claim("Alder utilise 8 GPU.", 1), Claim("La latence atteint 0,5 ms.", 1)]
        for part in ("La latence atteint ½ ms", "La latence atteint la moitié"):
            answer, _ = assemble(question, claims, "aucune", part, passages, passages)
            assert answer["missing"] is None


class TestWordsOfACell:
    """A cell gives a value: the sentence may only use usual words, and those of the table."""

    @pytest.mark.parametrize(
        "words",
        [
            "est battu avec 41,8.",
            "perd face à 41,8.",
            "échoue à atteindre 41,8.",
            "obtient au pire 41,8.",
            "obtient 41,8 sans dropout.",
            "était à 41,8 avant l’entraînement.",
            "améliore BLEU de 41,8.",
            "obtient une exactitude de 41,8.",
            "obtient un taux d’erreur de 41,8.",
            "utilise 41,8 paramètres.",
            "obtient 41,8 en français-français.",
            "obtient presque 41,8 de moins que le LSTM.",
        ],
    )
    def test_a_word_that_may_change_the_value(self, words):
        claim = Claim(f"Le grand Transformer {words}", 1)
        assert check(claim, table_page()).status == "withdrawn"

    @pytest.mark.parametrize(
        "sentence",
        [
            "Le modèle Transformer (big) atteint un score BLEU de 41,8 sur la tâche EN-FR.",
            "Dans le tableau, le Transformer (big) affiche une valeur de 41,8 en français.",
            "Transformer (big) obtient 41,8 pour la traduction de l’anglais vers le français.",
        ],
    )
    def test_the_usual_ways_to_give_a_value(self, sentence):
        assert check(Claim(sentence, 1), table_page()).status == "table"

    def test_the_pair_of_languages_of_a_text(self):
        text = (
            "Our model achieves 28.4 BLEU on the English-to-German translation task. "
            "On the English-to-French translation task, it reaches 41.8 after 3.5 days."
        )
        for sentence, status in (
            ("Le modèle atteint 28,4 BLEU sur la tâche anglais-allemand.", "text"),
            ("Le modèle atteint 28,4 BLEU sur la tâche anglais-français.", "withdrawn"),
            ("Le modèle atteint 41,8 en allemand.", "withdrawn"),
            ("Le modèle atteint 28,4 BLEU de l’allemand vers l’anglais.", "withdrawn"),
        ):
            assert check(Claim(sentence, 1), text_page(text)).status == status, sentence

    def test_the_figure_of_another_subject(self):
        assert check(Claim("Birch utilise 8 GPU.", 1), text_page(USES)).status == "withdrawn"
        assert check(Claim("Alder utilise 8 GPU de plus.", 1), text_page(USES)).status != "text"
        denied = text_page("Alder does not use 8 GPUs, it uses 16 GPUs in total.")
        assert check(Claim("Alder utilise 8 GPU.", 1), denied).status == "withdrawn"
        assert check(Claim("Alder utilise 16 GPU.", 1), denied).status == "text"


class TestReviewedAThirdTime:
    BEAM = "Table 2: BLEU scores with beam size 4."

    @pytest.mark.parametrize(
        ("rows", "sentence", "status"),
        [
            (("Score|Memory (KB)", "-8|8", "16|12"), "Au moins 8 points pour Alder.", "withdrawn"),
            (("Score|Memory (KB)", "-8|8", "16|12"), "Alder utilise 8 kbit.", "withdrawn"),
            (("Score|Memory (KB)", "-8|8", "16|12"), "Alder utilise 8 ko.", "table"),
            (("Layers|Heads", "8|12", "16|10"), "Alder a 8 têtes.", "withdrawn"),
            (("Layers|Heads", "8|12", "16|10"), "Alder a 8 couches.", "table"),
            (
                ("Accuracy (%)|Relative gain (%)", "80|12", "67|6"),
                "Alder obtient un gain relatif de 80 %.",
                "withdrawn",
            ),
            (("Parameters", "10^6", "25"), "Alder utilise 10 paramètres.", "withdrawn"),
        ],
    )
    def test_a_small_table(self, rows, sentence, status):
        head, first, second = (tuple(row.split("|")) for row in rows)
        lines = [("Model", *head), ("Alder", *first), ("Birch", *second)]
        passages = table_page("Table 1: Results.", lines)
        assert check(Claim(sentence, 1), passages).status == status

    @pytest.mark.parametrize(
        ("sentence", "status"),
        [
            ("Le grand Transformer obtient 41,8 en traduction FR → EN.", "withdrawn"),
            ("Le grand Transformer obtient - 41,8.", "withdrawn"),
            ("Le grand Transformer n’atteint point 41,8.", "withdrawn"),
            ("41,8 > le score du grand Transformer.", "withdrawn"),
            ("Pour la paire EN-FR, le grand Transformer obtient 41,8.", "table"),
            ("Le score BLEU du grand Transformer est égal à 41,8.", "table"),
        ],
    )
    def test_a_sentence_about_the_cell(self, sentence, status):
        assert check(Claim(sentence, 1), table_page(self.BEAM)).status == status

    @pytest.mark.parametrize(
        ("text", "sentence"),
        [
            (
                "On English-to-French, our big model with beam size 8 has a BLEU score of 41.0.",
                "Le score obtenu est de 41,0.",
            ),
            (
                "For the LSTM on English-to-French, our big model has a BLEU score of 41.0.",
                "Le score obtenu est de 41,0.",
            ),
            (
                "On English-to-French, our big model has a BLEU score of 41.0. Latency is 41.0 ms.",
                "La latence est de 41,0 ms.",
            ),
        ],
    )
    def test_two_values_of_different_things(self, text, sentence):
        (table,) = table_page(self.BEAM)
        (source,) = text_page(text)
        table["id"], source["id"] = 1, 2
        answer, _ = assemble("", [Claim(sentence, 1)], "aucune", "", [source], [table, source])
        assert [one["status"] for one in answer["claims"]] != ["two_values"]
        if "Latency" not in text:
            claim = Claim("Le grand Transformer obtient 41,8.", 1)
            answer, _ = assemble("", [claim], "aucune", "", [table], [table, source])
            assert [one["status"] for one in answer["claims"]] == ["table"]

    @pytest.mark.parametrize(
        ("text", "sentence", "status"),
        [
            ("", "Alder utilise 8 GPU pendant ½ heure.", "withdrawn"),
            ("", "Alder fonctionne pendant ½ heure.", "withdrawn"),
            ("", "La deuxième couche utilise 8 GPU.", "withdrawn"),
            ("", "Alder utilise 8 GPU pendant un million de secondes.", "withdrawn"),
            ("", "Alder utilise un million de GPU.", "withdrawn"),
            ("Alder reads one million words here.", "Alder lit un million de mots.", "text"),
            ("Alder uses at least 8 GPUs here.", "Au moins 8 GPU sont nécessaires.", "text"),
            ("Alder takes 8 steps to reach the goal.", "Alder effectue 8 pas.", "text"),
            (
                "Alder keeps only 2 heads after pruning.",
                "Alder ne garde qu’environ 2 têtes.",
                "text",
            ),
            ("Alder keeps only 2 heads after pruning.", "Alder ne garde pas 2 têtes.", "withdrawn"),
            (
                "Alder has 10^6 parameters in total, all invented.",
                "Alder a 10 paramètres.",
                "withdrawn",
            ),
            (
                "Alder has 10^6 parameters in total, all invented.",
                "Alder a 10^6 paramètres.",
                "text",
            ),
            (
                "Alder has 10^6 parameters in total, all invented.",
                "Alder a un million de paramètres.",
                "text",
            ),
        ],
    )
    def test_quantities_of_a_text(self, text, sentence, status):
        text = text or "Alder runs for 12 hours on 8 GPUs. Each step takes 1 second."
        assert check(Claim(sentence, 1), text_page(text)).status == status

    def test_a_withdrawn_fraction_is_not_a_missing_part(self):
        passages = text_page("Alder runs for 12 hours on 8 GPUs. Each step takes 1 second.")
        passages[0]["id"] = 1
        question = "Combien de GPU utilise Alder et quelle latence atteint-il sur 12 GPU ?"
        claims = [Claim("Alder utilise 8 GPU.", 1), Claim("La latence atteint 0,5 ms.", 1)]
        part = "La latence atteint ½ ms"
        answer, _ = assemble(question, claims, "aucune", part, passages, passages)
        assert answer["missing"] is None


def small_table(caption: str, *rows: str) -> list[dict]:
    head, *lines = (tuple(row.split("|")) for row in rows)
    return table_page(caption, [("Model", *head), *lines])


class TestReviewedAFourthTime:
    BEAM = "Table 2: BLEU scores with beam size 4."

    @pytest.mark.parametrize(
        ("said", "status"),
        [
            ("— 41,8", "withdrawn"),
            ("±41,8", "withdrawn"),
            ("± 41,8", "withdrawn"),
            ("≠ 41,8", "withdrawn"),
            ("(− 41,8)", "withdrawn"),
            ("41,8 ‰", "withdrawn"),
            ("41,8/0", "withdrawn"),
            ("41,8 points par modèle", "withdrawn"),
            ("un score de 4 avec un beam de 41,8", "withdrawn"),
            ("un score de 4 en 41,8 points", "withdrawn"),
            ("4 et 41,8 en français", "withdrawn"),
            ("41,8 en traduction EN ← FR", "withdrawn"),
            ("41,8 en traduction FR–FR", "withdrawn"),
            ("41,8 en traduction FR EN", "withdrawn"),
            ("41,8 en traduction FR—EN", "withdrawn"),
            ("41,8 en traduction FR⇒EN", "withdrawn"),
            ("41,8 en traduction FR↔EN", "withdrawn"),
            ("41,8 en traduction EN → EN", "withdrawn"),
            ("41,8 en traduction EN -> FR", "table"),
            ("41,8 en traduction EN → FR", "table"),
            ("41,8 (EN-FR)", "table"),
            ("41,8 points en anglais-français", "table"),
            ("41,8 avec un faisceau de 4", "table"),
            ("41,8 avec un faisceau de 8", "withdrawn"),
        ],
    )
    def test_the_big_transformer(self, said, status):
        claim = Claim(f"Le grand Transformer obtient {said}.", 1)
        assert check(claim, table_page(self.BEAM)).status == status

    LETTERS = ("Table 1: Models with 8 heads.", "Layers|Parameters", "A|12|2^8", "B|16|512")
    SIZES = ("Table 1: Results.", "Score", "Alder (S)|8", "Alder (L)|16")
    GAIN = ("Table 1: Results.", "BLEU score|Relative gain (%)", "Alder|28|12", "Birch|36|8")
    MEMORY = ("Table 1: Results.", "BLEU score|Memory (KB)", "Alder|80|12", "Birch|67|6")
    TIME = (
        "Table 1: Accuracy (in percent) and runtime.",
        "Accuracy|Time (In seconds)",
        "Alder|90|8",
        "Birch|80|12",
    )
    COUNT = (
        "Table 1: Accuracy (in percent) and parameter count.",
        "Accuracy|Parameters",
        "Alder|90|12",
        "Birch|80|14",
    )

    @pytest.mark.parametrize(
        ("table", "sentence", "status"),
        [
            (LETTERS, "Le modèle B a 12 couches.", "withdrawn"),
            (LETTERS, "B a 12 couches.", "withdrawn"),
            (LETTERS, "Le modèle A a 12 couches.", "table"),
            (LETTERS, "Le modèle A a 12 têtes.", "withdrawn"),
            (LETTERS, "Le modèle A a 8 couches et 12 têtes.", "withdrawn"),
            (LETTERS, "Le modèle A a 8 paramètres.", "withdrawn"),
            (SIZES, "La version B de Alder obtient 8 points.", "withdrawn"),
            (SIZES, "Alder (S) obtient 8 points.", "table"),
            (GAIN, "Alder obtient un score de 12 points.", "withdrawn"),
            (GAIN, "Alder a un taux de 12 %.", "withdrawn"),
            (GAIN, "Alder obtient un gain relatif de 12 %.", "table"),
            (GAIN, "Alder obtient un score de 28 points.", "table"),
            (MEMORY, "Alder obtient un score de 12.", "withdrawn"),
            (MEMORY, "Alder obtient 12 points.", "withdrawn"),
            (MEMORY, "Alder utilise 12 ko.", "table"),
            (TIME, "Le temps d’Alder est de 8 %.", "withdrawn"),
            (TIME, "Alder prend 8 secondes.", "table"),
            (TIME, "Alder obtient une exactitude de 90 %.", "table"),
            (COUNT, "Alder utilise 12 % de paramètres.", "withdrawn"),
            (COUNT, "Alder atteint 12 %.", "withdrawn"),
            (COUNT, "Alder a 12 paramètres.", "table"),
        ],
    )
    def test_a_small_table(self, table, sentence, status):
        assert check(Claim(sentence, 1), small_table(*table)).status == status

    def test_a_unit_of_the_caption_goes_to_its_own_column(self):
        result = check(Claim("Alder a 12 paramètres.", 1), small_table(*self.COUNT))
        assert result.provenance["unit"] is None

    @pytest.mark.parametrize("cell", ["8 / 10", "- 8", "8:20", "8:1", "8 x 10 ^ -6", "8+/-2"])
    def test_a_cell_that_holds_more_than_a_value(self, cell):
        passages = small_table("Table 1: Results.", "Score", f"Alder|{cell}", "Birch|16")
        assert check(Claim("Alder obtient un score de 8.", 1), passages).status != "table"

    @pytest.mark.parametrize("cell", ["8", "8 ± 2", "8 (2)", "8%", "8*", "8.0", "~8"])
    def test_a_clear_cell(self, cell):
        passages = small_table("Table 1: Results.", "Score", f"Alder|{cell}", "Birch|16")
        assert check(Claim("Alder obtient un score de 8.", 1), passages).status == "table"

    START = "On English-to-French, our big model"

    @pytest.mark.parametrize(
        ("text", "are_two"),
        [
            (f"{START} has a BLEU score of 41.0.", True),
            (f"{START} has a BLEU score of 41.0, outperforming all of the best models.", True),
            (f"{START} has a BLEU score of 41.0 with beam size 4.", True),
            (f"{START} has a BLEU score of 41.0 with beam size 8.", False),
            (f"{START} has a BLEU score of 39.8 with beam size 8.", False),
            (f"{START} with beam size 8 has a BLEU score of 39.8.", False),
            (f"{START} has a BLEU score of 41.0 on the training set.", False),
            (f"{START} has a BLEU score of 41.0 on WMT 2015.", False),
            (f"{START} has a BLEU score of 41.0 on a different dataset.", False),
            (f"{START} has a BLEU score of 41.0, but only on the validation set.", False),
            (f"{START} has a BLEU score of 41.0 for the small model.", False),
            (f"{START} (LSTM) has a BLEU score of 41.0.", False),
            ("On WMT 2015 English-to-French, our big model has a BLEU score of 41.0.", False),
        ],
    )
    @pytest.mark.parametrize("side", ["table", "text"])
    def test_two_values(self, text, are_two, side):
        # A setting of the caption that the text does not say settles nothing (see below).
        caption = self.BEAM if "beam" in text else "Table 2: BLEU scores."
        (table,), (source,) = table_page(caption), text_page(text)
        table["id"], source["id"] = 1, 2
        value = "39,8" if "39.8" in text else "41,0"
        sentence = {
            "table": "Le grand Transformer obtient 41,8.",
            "text": f"Le score obtenu est de {value}.",
        }[side]
        cited = {"table": table, "text": source}[side]
        answer, _ = assemble("", [Claim(sentence, 1)], "aucune", "", [cited], [table, source])
        assert ([one["status"] for one in answer["claims"]] == ["two_values"]) == are_two

    def test_a_share_and_a_percentage_are_the_same_value(self):
        (table,) = small_table("Table 1: Results.", "Accuracy (%)", "Alder|80", "Birch|67")
        (source,) = text_page("On this task, Alder has an accuracy of 0.8, as we expected here.")
        table["id"], source["id"] = 1, 2
        claim = Claim("Alder obtient une exactitude de 80 %.", 1)
        answer, _ = assemble("", [claim], "aucune", "", [table], [table, source])
        assert [one["status"] for one in answer["claims"]] == ["table"]

    HOURS = "Alder runs for 8 hours on two GPUs in this experiment."
    SCORE = "Alder achieves a score of 8 on this benchmark."
    ONLY = "Alder uses 8 GPUs with no dropout during training."

    @pytest.mark.parametrize(
        ("text", "sentence", "status"),
        [
            (HOURS, "Alder tourne pendant huit heures et demie.", "withdrawn"),
            (HOURS, "Alder tourne pendant 8 heures et demie sur deux GPU.", "withdrawn"),
            (HOURS, "Alder utilise deux GPU pendant une demi-heure.", "withdrawn"),
            (HOURS, "Alder tourne pendant une quinzaine de jours.", "withdrawn"),
            (HOURS, "Alder utilise deux GPU à la onzième étape.", "withdrawn"),
            (HOURS, "Alder utilise deux GPU pendant un semestre.", "withdrawn"),
            (HOURS, "Alder utilise deux dizaines de GPU.", "withdrawn"),
            (HOURS, "Alder utilise 8 / 2 GPU.", "withdrawn"),
            (HOURS, "Alder utilise 2 GPU sur 8.", "withdrawn"),
            (HOURS, "Alder utilise 2 GPU par jour.", "withdrawn"),
            (HOURS, "Alder consomme 8 kilojoules.", "withdrawn"),
            (HOURS, "Alder traite des millions de mots.", "withdrawn"),
            (HOURS, "Alder tourne pendant huit heures sur deux GPU.", "text"),
            (HOURS, "Le masque met à −∞ les valeurs interdites.", "to_check"),
            (HOURS, "Les produits sont divisés par √dk.", "to_check"),
            (HOURS, "Alder utilise √8 GPU.", "withdrawn"),
            (SCORE, "Alder a un score de moins huit.", "withdrawn"),
            (SCORE, "Alder a un score de − huit.", "withdrawn"),
            (SCORE, "Alder obtient un score de (− 8).", "withdrawn"),
            (SCORE, "Alder obtient un score de huit centièmes.", "withdrawn"),
            (SCORE, "Alder obtient un score négatif de 8.", "withdrawn"),
            (SCORE, "Alder obtient un score de 8 au maximum.", "withdrawn"),
            (SCORE, "Alder obtient un score de 8.", "text"),
            (ONLY, "Alder n’utilise pas 8 GPU.", "withdrawn"),
            (ONLY, "Alder n’utilise jamais 8 GPU.", "withdrawn"),
            (ONLY, "Alder utilise 8 GPU de moins.", "withdrawn"),
            (ONLY, "Alder utilise au minimum 8 GPU.", "withdrawn"),
            (ONLY, "Alder utilise davantage de GPU que 8.", "withdrawn"),
            (ONLY, "Alder utilise 8 GPU et n’a pas de dropout.", "text"),
            (
                "Alder only uses 8 GPUs in total during training.",
                "Alder n’utilise au total que 8 GPU.",
                "text",
            ),
            (
                "Alder gains 8 percent relative to Birch, which is large.",
                "Alder gagne 8 points par rapport à Birch.",
                "withdrawn",
            ),
            (
                "Alder uses 8 GPUs at most during the whole training.",
                "Alder utilise 8 GPU au maximum.",
                "text",
            ),
            (
                "Alder reads 8 tokens per second on this machine.",
                "Alder lit 8 tokens par seconde.",
                "text",
            ),
        ],
    )
    def test_a_text(self, text, sentence, status):
        assert check(Claim(sentence, 1), text_page(text)).status == status

    def test_a_quantity_in_letters_is_not_a_missing_part(self):
        passages = text_page(self.HOURS)
        passages[0]["id"] = 1
        question = "Combien de GPU utilise Alder et quelle latence moyenne atteint ce modèle ?"
        claims = [Claim("Alder utilise deux GPU.", 1)]
        for part, shown in (
            ("La latence moyenne du modèle atteint un quart de ms", None),
            ("La latence moyenne du modèle", None),  # not the words of the reader
            ("Quelle latence moyenne atteint", "quelle latence moyenne atteint"),
        ):
            answer, _ = assemble(question, claims, "aucune", part, passages, passages)
            assert answer["missing"] == shown


class TestLineOfATable:
    """The figure of a table is shown in a line copied by the code, never in the model's words."""

    @pytest.mark.parametrize(
        ("sentence", "rows"),
        [
            ("Alder obtient 8 avec dropout.", ("Score", "Alder|16", "Alder without dropout|8")),
            ("Alder obtient 8 avec dropout.", ("Score", "Alder|16", "Alder w/o dropout|8")),
            ("ResNet-101 a un score de 8.", ("Score", "ResNet-50 (ours)|8", "ResNet-101 (ours)|9")),
            ("Alder atteint 8 % en top-5.", ("Top-1 acc. (%)|Top-5 acc. (%)", "Alder|8|92.9")),
            ("Alder a 65 paramètres.", ("Params (M)|Score", "Alder|65|25.8", "Birch|213|26.4")),
            ("Alder consomme 8.", ("Score", "Alder|8", "Birch|16")),
            ("Alder obtient 8 sur chaque tâche.", ("Score", "Alder|8", "Birch|16")),
            ("Alder obtient un score de 8.", ("Latency", "Alder|8", "Birch|16")),
        ],
    )
    def test_no_word_of_the_model_is_shown(self, sentence, rows):
        table = small_table("Table 1: Results.", *rows)
        result = check(Claim(sentence, 1), table)
        if result.status == "withdrawn":
            assert result.sentence == ""
            return
        place = result.provenance
        assert result.status == "table"
        assert result.sentence != sentence
        assert result.sentence == (
            f"Tableau 1, ligne « {place['row']} », colonne « {place['column']} » : {place['value']}"
        )
        printed = {row["label"]: row["cells"] for row in table[0]["table"]["rows"]}
        assert place["value"] in [cell["text"] for cell in printed[place["row"]]]

    def test_the_line_names_the_table_the_row_the_group_and_the_column(self):
        result = check(
            Claim("Le grand Transformer obtient 28,4 en anglais-allemand.", 1), table_page()
        )
        assert result.sentence == (
            "Tableau 2, ligne « Transformer (big) », colonne « EN-DE » : 28.4"
        )
        (figure,) = result.figures
        assert result.sentence[figure["start"] : figure["end"]] == "28.4"

    def test_the_line_gives_the_group_when_columns_share_a_name(self):
        claim = Claim(
            "Le grand Transformer obtient 41,8.", 1, "Transformer (big)", "EN-FR", "BLEU", "41.8"
        )
        assert check(claim, grouped_page()).sentence == (
            "Tableau 2, ligne « Transformer (big) », colonne « BLEU, EN-FR » : 41.8"
        )

    def test_two_cells_of_a_table_are_two_claims(self):
        table = small_table("Table 1: Results.", "Score", "Alder|8", "Birch|16")
        table[0]["id"] = 1
        claims = [
            Claim("Alder obtient un score de 8.", 1),
            Claim("Birch obtient un score de 16.", 1),
        ]
        answer, _ = assemble("", claims, "aucune", "", table, table)
        assert [claim["provenance"]["value"] for claim in answer["claims"]] == ["8", "16"]


class TestReviewedAFifthTime:
    HOURS = "Alder runs for 8 hours on two GPUs in this experiment."
    SCORE = "Alder achieves a score of 8 on this benchmark."

    @pytest.mark.parametrize(
        ("text", "sentence"),
        [
            (HOURS, "Alder utilise le quintuple de GPU."),
            (HOURS, "Alder tourne pendant une journée entière."),
            (HOURS, "La seconde couche utilise deux GPU."),
            (HOURS, "Alder utilise 2 des 8 GPU."),
            (HOURS, "Alder utilise de 2 à 8 GPU."),
            (HOURS, "Alder utilise 2 GPU chaque jour."),
            (HOURS, "Alder tourne au-delà de 8 heures."),
            (HOURS, "Alder tourne maximum 8 heures."),
            (SCORE, "Alder obtient un score de 8 pourcent."),
            (SCORE, "Alder obtient un score de 8 joules."),
            (SCORE, "Alder obtient un score de \u20118."),
            (SCORE, "Alder obtient un score de \uff0d8."),
            (SCORE, "Alder obtient un score nul."),
            (SCORE, "Le score d’Alder chute de 8 points."),
            (SCORE, "Alder est décrit sur huggingface.co/alder."),
            (SCORE, "Alder est décrit sur alder.xyz et ailleurs."),
            ("The fifth layer of Alder uses GPUs here.", "Alder utilise un cinquième des GPU."),
            ("ResNet-101 uses 8 GPUs during training.", "ResNet-10 utilise 8 GPU."),
            ("RoBERTa uses 8 GPUs during the training.", "BERT utilise 8 GPU."),
            ("GPT-3.5 uses 8 GPUs during the training.", "GPT-3 utilise 8 GPU."),
            (
                "Alder has 4 layers and is trained for 4,000 steps overall.",
                "Alder est entraîné pendant 4,000 étapes.",
            ),
            (
                "Alder improves on Birch. Alder is trained on 8 GPUs in this experiment.",
                "Alder gagne 8 GPU.",
            ),
        ],
    )
    def test_a_wrong_sentence_is_withdrawn(self, text, sentence):
        assert check(Claim(sentence, 1), text_page(text)).status == "withdrawn"

    @pytest.mark.parametrize(
        ("text", "sentence"),
        [
            ("Alder uses 2 to 8 GPUs in this experiment.", "Alder utilise de 2 à 8 GPU."),
            ("Alder uses 2 of the 8 GPUs in this experiment.", "Alder utilise 2 des 8 GPU."),
            ("The second layer uses 8 GPUs in this case.", "La seconde couche utilise 8 GPU."),
            ("GPT-3.5 uses 8 GPUs during the training.", "GPT-3.5 utilise 8 GPU."),
            ("Alder obtains a loss of 8.125 at the end.", "Alder obtient une perte de 8,125."),
            (
                "Alder is trained for 4,000 steps overall.",
                "Alder est entraîné pendant 4 000 étapes.",
            ),
        ],
    )
    def test_the_right_one_is_kept(self, text, sentence):
        assert check(Claim(sentence, 1), text_page(text)).status == "text"

    @pytest.mark.parametrize(
        "end",
        [
            "improving to 41.8 with averaged checkpoints.",
            "outperforming all models, on the validation set.",
        ],
    )
    def test_a_value_with_a_condition_is_not_a_second_value(self, end):
        (table,) = table_page("Table 2: BLEU scores with beam size 4.")
        start = "On English-to-French, our big model has a BLEU score of 41.0, "
        (text,) = text_page(start + end)
        table["id"], text["id"] = 1, 2
        claims = [Claim("Le grand Transformer obtient 41,8.", 1)]
        answer, _ = assemble("", claims, "aucune", "", [table], [table, text])
        assert [claim["status"] for claim in answer["claims"]] == ["table"]

    def test_a_missing_part_only_has_the_words_of_the_reader(self):
        passages = text_page(self.HOURS)
        passages[0]["id"] = 1
        question = "Combien de GPU utilise Alder et sa latence est-elle plus ou moins grande ?"
        claims = [Claim("Alder utilise deux GPU.", 1)]
        for part, shown in {
            "Sa latence est moins grande": None,
            "la latence est-elle plus grande": None,
            "Sa latence est-elle plus ou moins": "sa latence est-elle plus ou moins",
        }.items():
            answer, _ = assemble(question, claims, "aucune", part, passages, passages)
            assert answer["missing"] == shown


class TestReviewedByAnotherModel:
    SCORE = "Alder achieves a score of 8 on this benchmark."

    @pytest.mark.parametrize(
        ("text", "sentence"),
        [
            ("We train Alder for 4 hours on 30 GPUs here.", "L’entraînement dure 4 h 30."),
            (SCORE, "L’écart d’Alder au modèle de référence est de 8 points."),
            (SCORE, "La hausse du score d’Alder est de 8."),
            (SCORE, "Alder obtient un score de 8, au maximum."),
            (SCORE, "Alder obtient un maximum de 8."),
            (
                "Alder runs for 12 hours on 8 GPUs. Each step takes 1 second.",
                "Alder utilise 8 GPU par étape.",
            ),
            ("The second layer uses 8 GPUs in this case.", "La première couche utilise 8 GPU."),
            ("The third layer uses 8 GPUs in this case.", "La seconde couche utilise 8 GPU."),
        ],
    )
    def test_a_wrong_sentence_is_withdrawn(self, text, sentence):
        assert check(Claim(sentence, 1), text_page(text)).status == "withdrawn"

    @pytest.mark.parametrize(
        ("text", "sentence"),
        [
            ("The first layer uses 8 GPUs in this case.", "La première couche utilise 8 GPU."),
            (
                "The gap between Alder and Birch is 8 points.",
                "L’écart entre les modèles est de 8 points.",
            ),
            ("Alder uses 8 GPUs. Each step uses 2 GPUs.", "Alder utilise 2 GPU par étape."),
            ("Alder reaches a score of at most 8 here.", "Alder obtient un maximum de 8."),
        ],
    )
    def test_the_right_one_is_kept(self, text, sentence):
        assert check(Claim(sentence, 1), text_page(text)).status == "text"

    @pytest.mark.parametrize(
        ("pair", "status"), [("English-to-French", "table"), ("English-to-German", "two_values")]
    )
    def test_two_values_have_the_same_languages(self, pair, status):
        (table,) = small_table(
            "Table 2: BLEU scores on English-to-German.",
            "BLEU",
            "Transformer (base)|27.3",
            "Transformer (big)|28.4",
        )
        (text,) = text_page(f"On {pair}, our big model has a BLEU score of 41.0 today.")
        table["id"], text["id"] = 1, 2
        claims = [Claim("Le grand Transformer obtient 28,4.", 1)]
        answer, _ = assemble("", claims, "aucune", "", [table], [table, text])
        assert [claim["status"] for claim in answer["claims"]] == [status]

    def test_the_unit_of_the_caption_is_not_given_to_a_count(self):
        caption = "Table 1: Comparison with prior work (in percent)."
        table = small_table(caption, "Params|Accuracy", "Alder|65|90", "Birch|7|80")
        result = check(Claim("Alder utilise 65 paramètres.", 1, "Alder", "Params", "", "65"), table)
        assert result.provenance["unit"] is None
        assert result.provenance["unit_is_missing"]


class TestReviewedASecondTimeByAnotherModel:
    @pytest.mark.parametrize(
        ("text", "sentence"),
        [
            ("We train a second model on 8 GPUs in this case.", "La 2e couche utilise 8 GPU."),
            (
                "We train a second model on 8 GPUs in this case.",
                "La deuxième couche utilise 8 GPU.",
            ),
            ("We train a second model on 8 GPUs in this case.", "La seconde couche utilise 8 GPU."),
            ("The third step of Alder uses 8 GPUs here.", "La troisième couche utilise 8 GPU."),
            ("Alder uses one model with 8 GPUs in this case.", "La première couche utilise 8 GPU."),
            ("The first step of Alder uses 8 GPUs here.", "La première couche utilise 8 GPU."),
        ],
    )
    def test_a_rank_goes_with_its_noun(self, text, sentence):
        assert check(Claim(sentence, 1), text_page(text)).status == "withdrawn"

    @pytest.mark.parametrize(
        ("english", "french", "status"),
        [
            ("175 billion", "175 billions de", "withdrawn"),
            ("one billion", "un billion de", "withdrawn"),
            ("2 trillion", "2 trillions de", "withdrawn"),
            ("billions of", "des billions de", "withdrawn"),
            ("175 billion", "175 milliards de", "text"),
            ("2 trillion", "2 billions de", "text"),
            ("2 trillion", "2 000 milliards de", "text"),
        ],
    )
    def test_a_french_billion_is_a_thousand_english_ones(self, english, french, status):
        page = text_page(f"Alder has {english} parameters in this case.")
        assert check(Claim(f"Alder a {french} paramètres.", 1), page).status == status

    @pytest.mark.parametrize(
        ("text", "sentence"),
        [
            ("We train a second model on 8 GPUs in this case.", "Le second modèle utilise 8 GPU."),
            ("The second encoder layer uses 8 GPUs here.", "La 2e couche utilise 8 GPU."),
            ("In layer 1, Alder uses 8 GPUs in this case.", "La première couche utilise 8 GPU."),
            ("The first training step uses 8 GPUs here.", "La première étape utilise 8 GPU."),
        ],
    )
    def test_the_right_rank_is_kept(self, text, sentence):
        assert check(Claim(sentence, 1), text_page(text)).status == "text"

    @pytest.mark.parametrize(
        "caption",
        [
            "Accuracy in percent on the test set, and the number of parameters.",
            "Accuracy percentage on the test set, and the number of parameters.",
        ],
    )
    def test_a_unit_without_parentheses_goes_to_its_own_column(self, caption):
        table = small_table(f"Table 1: {caption}", "Accuracy|Params", "Alder|90|12", "Birch|80|7")
        count = check(Claim("Alder a 12 paramètres.", 1), table)
        assert (count.status, count.provenance["unit"]) == ("table", None)
        assert count.provenance["unit_is_missing"]
        score = check(Claim("Alder obtient une exactitude de 90 %.", 1), table)
        assert (score.status, score.provenance["unit"]) == ("table", "%")

    @pytest.mark.parametrize(
        ("caption", "text", "status"),
        [
            ("on newstest2013", "On English-to-French", "table"),
            ("on newstest2014", "On the WMT 2014 English-to-French task", "two_values"),
            ("with beam size 4", "On English-to-French", "table"),
            ("on the development set", "On English-to-French", "table"),
            ("on Europarl", "On English-to-French", "table"),
            ("of all models", "On English-to-French", "two_values"),
        ],
    )
    def test_two_values_need_the_condition_of_the_caption(self, caption, text, status):
        """« La même condition » is what the reader is told: a silent text does not prove it."""
        (table,) = table_page(f"Table 7: BLEU scores {caption}.")
        (source,) = text_page(f"{text}, our big model has a BLEU score of 41.0 today.")
        table["id"], source["id"] = 1, 2
        for claim, cited in (
            (Claim("Le grand Transformer obtient 41,8.", 1), table),
            (Claim("Le grand modèle obtient un score BLEU de 41,0.", 1), source),
        ):
            answer, _ = assemble("", [claim], "aucune", "", [cited], [table, source])
            expected = status if status == "two_values" or cited is table else "text"
            assert [one["status"] for one in answer["claims"]] == [expected]
