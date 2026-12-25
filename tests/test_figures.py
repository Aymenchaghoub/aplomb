"""Reading of the figures. A pure function, tested alone as the spec allows."""

from decimal import Decimal

import pytest

from aplomb.figures import figures, names


def read(text: str, language: str) -> list[tuple[str, str]]:
    return [(str(f.value.normalize()), f.unit) for f in figures(text, language)]


@pytest.mark.parametrize(
    ("french", "english"),
    [
        ("28,4", "28.4"),
        ("4 000", "4,000"),
        ("4\u202f000 étapes", "4,000 steps"),
        ("huit têtes", "eight heads"),
        ("8 têtes", "eight heads"),
        ("vingt-cinq couches", "twenty-five layers"),
        ("cent époques", "100 epochs"),
        ("65 milliards", "65B"),
        ("40 millions", "40M"),
        ("−0,39", "-0.39"),
        ("2,3 × 10^19", "2.3 · 10^19"),
        ("0,0002", "2e-4"),
        ("les deux méthodes", "both methods"),
    ],
)
def test_the_same_value_in_both_languages(french: str, english: str):
    [mine] = figures(french, "fr")
    [theirs] = figures(english, "en")
    assert mine.value == theirs.value


def test_a_comma_is_read_as_in_its_language():
    assert figures("4,000", "fr")[0].value == Decimal(4)
    assert figures("4,000", "en")[0].value == Decimal(4000)


@pytest.mark.parametrize(
    ("text", "language", "expected"),
    [
        ("66,0 %", "fr", [("66", "%")]),
        ("66.0% of nodes", "en", [("66", "%")]),
        ("un modèle de 21 Go", "fr", [("21", "Go")]),
        ("21 GB of memory", "en", [("21", "Go")]),
        ("en 4 bits", "fr", [("4", "bits")]),
        ("4-bit weights", "en", [("4", "bits")]),
        ("3,5 jours", "fr", [("3.5", "jours")]),
        ("70.3 (7s)", "en", [("70.3", ""), ("7", "s")]),
        ("16 fois plus rapide", "fr", [("16", "fois")]),
    ],
)
def test_units(text: str, language: str, expected: list):
    assert read(text, language) == expected


@pytest.mark.parametrize("text", ["une couche cachée", "un modèle", "la première couche"])
def test_an_article_is_not_a_figure(text: str):
    assert figures(text, "fr") == []


def test_an_article_before_a_unit_is_a_figure():
    assert read("une heure de calcul", "fr") == [("1", "h")]
    assert read("one hour of training", "en") == [("1", "h")]
    assert read("one layer", "en") == []


@pytest.mark.parametrize("text", ["A2C", "GPT-4", "NF4", "ChatGPT-3.5", "P100", "a 3D view"])
def test_a_name_is_not_a_figure(text: str):
    assert figures(text, "en") == []


def test_names_are_listed():
    assert names("GPT-4 bat A2C, NF4 et LLaMA-65B") == ["GPT-4", "A2C", "NF4", "LLaMA-65B"]


def test_places_and_citations_are_told_from_values():
    kinds = [f.kind for f in figures("Table 2 shows 41.8, see Section 6.1 and [28, 31].", "en")]
    assert kinds == ["table", "value", "section", "citation", "citation"]
    assert [f.kind for f in figures("introduced in Gori et al. (2005)", "en")] == ["citation"]
    assert [f.kind for f in figures("Le tableau 2 donne 41,8", "fr")] == ["table", "value"]


def test_bounds():
    assert [f.bound for f in figures("moins de 10 % et 5 %", "fr")] == ["<", ""]
    assert [f.bound for f in figures("p < 0.05, about 3 GB", "en")] == ["<", "~"]
