"""The answers of the person who validated the search, and what is computed from them."""

import json

from evaluation import validation


def row(judged_right: int | None = None) -> dict:
    shown = [{"page": 1, "debut": f"passage {i}", "attendu": i == judged_right} for i in range(5)]
    return {"id": "q", "rang": None if judged_right is None else judged_right + 1, "trouves": shown}


def test_a_shown_passage_nobody_judged_is_not_a_failure():
    refused = {(1, "passage 0"): "non"}
    assert validation.found(row(), refused, {"oui"}) is None


def test_i_do_not_know_is_not_a_failure():
    doubtful = {(1, f"passage {i}"): "?" if i == 3 else "non" for i in range(5)}
    assert validation.found(row(), doubtful, {"oui", "partie"}) is None


def test_a_question_fails_only_when_its_five_passages_were_refused():
    refused = {(1, f"passage {i}"): "non" for i in range(5)}
    assert validation.found(row(), refused, {"oui"}) is False


def test_a_partial_answer_counts_only_in_the_broad_score():
    verdicts = {(1, "passage 2"): "partie"}
    assert validation.found(row(2), verdicts, {"oui"}) is None
    assert validation.found(row(2), verdicts, {"oui", "partie"}) is True


def test_the_answers_hold_one_verdict_for_each_passage_of_the_sheet():
    answers = json.loads(validation.ANSWERS.read_text(encoding="utf-8"))
    verdicts = [value for name, value in answers.items() if not name.endswith("-note")]
    assert {name: verdicts.count(name) for name in ("oui", "partie", "non")} == {
        "oui": 16,
        "partie": 8,
        "non": 7,
    }
    assert len(verdicts) == 31
    assert not any(value for name, value in answers.items() if name.endswith("-note"))


def test_the_published_results_are_those_of_the_published_answers():
    published = json.loads(validation.OUT.read_text(encoding="utf-8"))
    assert published == validation.results()
