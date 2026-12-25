"""The identity sheet: facts with their source and date, refreshed only on demand."""

from __future__ import annotations

import pytest

from aplomb import library as library_module
from tests.support.app import running
from tests.support.fake_arxiv import FakeArxiv, Paper, stamped


@pytest.fixture
def paper() -> Paper:
    return Paper(versions=2, pdf=stamped("2401.00001v2"))


@pytest.fixture
def arxiv(paper) -> FakeArxiv:
    return FakeArxiv(paper)


@pytest.fixture
def app(settings, arxiv):
    with running(settings, arxiv) as app:
        yield app


@pytest.fixture
def later(monkeypatch):
    """Call it once the article is imported: what follows happens on another day."""
    return lambda: monkeypatch.setattr(library_module, "now", lambda: "2030-01-01T00:00:00Z")


def test_every_fact_comes_with_its_date(app):
    article_id = app.run("2401.00001")["article_id"]
    sheet = app.http.get(f"/api/articles/{article_id}/identity").json()
    identity = sheet["identity"]
    assert (sheet["arxiv_id"], sheet["version"]) == ("2401.00001", 2)
    assert identity["record"]["authors"] == ["Ada Fictive", "Bruno Inventé"]
    assert identity["record"]["comment"] == "3 pages, invented results"
    assert identity["record"]["version_date"] == "2024-02-02T10:00:00Z"
    assert [v["number"] for v in identity["versions"]] == [1, 2]
    assert identity["stamp"] == "2401.00001v2"
    assert identity["record_checked_at"] and identity["versions_checked_at"]


def test_reading_the_sheet_asks_nothing_to_arxiv(app, arxiv):
    article_id = app.run("2401.00001")["article_id"]
    before = len(arxiv.requests)
    app.http.get(f"/api/articles/{article_id}/identity")
    assert len(arxiv.requests) == before


def test_what_arxiv_did_not_say_stays_unknown(app, arxiv, paper):
    arxiv.oai_down, paper.comment = True, None
    article_id = app.run("2401.00001v2")["article_id"]
    identity = app.http.get(f"/api/articles/{article_id}/identity").json()["identity"]
    assert identity["versions"] is None
    assert identity["versions_checked_at"] is None
    assert identity["record"]["comment"] is None


def test_refresh_shows_a_newer_version_and_a_withdrawal(app, paper, later):
    article_id = app.run("2401.00001")["article_id"]
    later()
    paper.versions, paper.withdrawn, paper.comment = 3, (2,), "Withdrawn: invented reason."
    answer = app.http.post(f"/api/articles/{article_id}/identity")
    assert answer.status_code == 200
    identity = answer.json()["identity"]
    assert answer.json()["version"] == 2, "the version being read never changes"
    assert [(v["number"], v["withdrawn"]) for v in identity["versions"]] == [
        (1, False),
        (2, True),
        (3, False),
    ]
    assert identity["record"]["comment"] == "Withdrawn: invented reason."
    assert identity["record_checked_at"] == "2030-01-01T00:00:00Z"
    assert app.http.get(f"/api/articles/{article_id}/identity").json() == answer.json()


@pytest.mark.parametrize("trouble", ["down", "other article", "unknown"])
def test_a_failed_refresh_keeps_the_old_sheet(app, arxiv, paper, later, trouble):
    article_id = app.run("2401.00001")["article_id"]
    before = app.http.get(f"/api/articles/{article_id}/identity").json()
    later()
    if trouble == "down":
        arxiv.down = True
    elif trouble == "other article":
        paper.answers_as = "2401.99999v2"
    else:
        arxiv.papers.clear()
    answer = app.http.post(f"/api/articles/{article_id}/identity")
    assert (answer.status_code, answer.json()["code"]) == (503, "refresh_failed")
    assert app.http.get(f"/api/articles/{article_id}/identity").json() == before


def test_a_partial_refresh_keeps_the_old_versions_with_their_date(app, arxiv, paper, later):
    article_id = app.run("2401.00001")["article_id"]
    before = app.http.get(f"/api/articles/{article_id}/identity").json()["identity"]
    later()
    arxiv.oai_down, paper.comment = True, "A new comment"
    after = app.http.post(f"/api/articles/{article_id}/identity").json()["identity"]
    assert after["record"]["comment"] == "A new comment"
    assert after["versions"] == before["versions"]
    assert after["versions_checked_at"] == before["versions_checked_at"]
    assert after["stamp"] == before["stamp"]


def test_no_score_anywhere(app):
    article_id = app.run("2401.00001")["article_id"]
    text = app.http.get(f"/api/articles/{article_id}/identity").text.lower()
    assert not any(word in text for word in ("score", "confidence", "reliab", "fiab"))
