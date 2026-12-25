"""Import an article and open its PDF."""

from __future__ import annotations

import dataclasses
import hashlib

import pytest

from tests.support.app import App, running
from tests.support.fake_arxiv import FakeArxiv, Paper


def test_an_imported_article_can_be_opened(app: App, arxiv: FakeArxiv):
    job = app.run("https://arxiv.org/abs/2401.00001v1")

    assert job["state"] == "done"
    article = app.http.get(f"/api/articles/{job['article_id']}").json()
    assert article["title"] == "Quillon: Gated Relays for Low-Cost Translation"
    assert article["authors"] == ["Ada Fictive", "Bruno Inventé"]
    assert (article["arxiv_id"], article["version"], article["page_count"]) == ("2401.00001", 1, 3)
    pdf = app.http.get(f"/api/articles/{article['id']}/pdf")
    assert pdf.headers["content-type"] == "application/pdf"
    assert pdf.content == arxiv.papers["2401.00001"].pdf
    assert hashlib.sha256(pdf.content).hexdigest() == article["sha256"]


@pytest.mark.parametrize(
    "text",
    [
        "2401.00001",
        " 2401.00001v3 ",
        "arXiv:2401.00001",
        "arxiv.org/abs/2401.00001",
        "http://arxiv.org/pdf/2401.00001v3.pdf",
        "https://www.arxiv.org/html/2401.00001v3",
        "https://arxiv.org/abs/2401.00001?context=cs#top",
    ],
)
def test_links_and_identifiers_are_recognised(settings, text: str):
    with running(settings, FakeArxiv(Paper(versions=3))) as app:
        job = app.run(text)
        assert (job["state"], job["version"]) == ("done", 3)


def test_old_identifiers_are_recognised(settings):
    with running(settings, FakeArxiv(Paper(arxiv_id="hep-th/9901001"))) as app:
        assert app.run("hep-th/9901001")["state"] == "done"
        assert app.run("https://arxiv.org/abs/hep-th/9901001v1")["already_present"]


@pytest.mark.parametrize(
    "text",
    [
        "",
        "attention is all you need",
        "https://example.org/abs/2401.00001",
        "https://arxiv.org.example.org/abs/2401.00001",
        "https://arxiv.org/list/cs.CL/recent",
        "file:///abs/2401.00001",
        "2401.00001v0",
        "2401.00001/../../x",
    ],
)
def test_anything_else_is_refused_before_any_request(app: App, arxiv: FakeArxiv, text: str):
    answer = app.http.post("/api/imports", json={"reference": text})
    assert answer.status_code == 400
    assert answer.json()["code"] == "invalid_reference"
    assert arxiv.requests == []


def test_the_library_survives_a_restart(settings, arxiv: FakeArxiv):
    with running(settings, arxiv) as app:
        article_id = app.run("2401.00001")["article_id"]
        app.http.put(f"/api/articles/{article_id}/page", json={"page": 2})
    with running(settings, FakeArxiv()) as app:
        [article] = app.articles()
        assert (article["id"], article["last_page"]) == (article_id, 2)
        assert app.http.get(f"/api/articles/{article_id}/pdf").status_code == 200


def test_a_page_outside_the_article_is_refused(app: App):
    article_id = app.run("2401.00001")["article_id"]
    assert app.http.put(f"/api/articles/{article_id}/page", json={"page": 4}).status_code == 400
    assert app.articles()[0]["last_page"] == 1


def test_requests_to_arxiv_are_spaced(settings, arxiv: FakeArxiv):
    with running(dataclasses.replace(settings, arxiv_delay=0.3), arxiv) as app:
        app.start("2401.00001")
        assert app.run("2401.00001v1")["state"] == "done"
    times = [moment for moment, _ in arxiv.requests]
    assert len(times) >= 3
    assert all(b - a >= 0.29 for a, b in zip(times, times[1:], strict=False))


def test_arxiv_gets_three_seconds_by_default():
    from aplomb.config import Settings

    assert Settings().arxiv_delay >= 3


def test_a_modified_pdf_is_not_served(app: App):
    article_id = app.run("2401.00001")["article_id"]
    [file] = app.files()
    file.write_bytes(file.read_bytes() + b"%")
    answer = app.http.get(f"/api/articles/{article_id}/pdf")
    assert answer.status_code == 400
    assert answer.json()["code"] == "pdf_changed"


class TestOnlyThisMachine:
    def test_another_host_name_is_refused(self, app: App):
        answer = app.http.get("/api/articles", headers={"host": "evil.example:8400"})
        assert answer.status_code == 403

    @pytest.mark.parametrize(
        "headers",
        [
            {"origin": "https://evil.example"},
            {"origin": "http://127.0.0.1:9999"},
            {"origin": "null"},
            {"sec-fetch-site": "cross-site"},
        ],
    )
    def test_another_site_cannot_write(self, app: App, arxiv: FakeArxiv, headers: dict):
        answer = app.http.post("/api/imports", json={"reference": "2401.00001"}, headers=headers)
        assert answer.status_code == 403
        assert arxiv.requests == []

    def test_the_page_itself_can_write(self, app: App):
        headers = {"origin": "http://127.0.0.1:8400", "sec-fetch-site": "same-origin"}
        answer = app.http.post("/api/imports", json={"reference": "2401.00001"}, headers=headers)
        assert answer.status_code == 202

    def test_files_outside_the_interface_are_not_served(self, app: App):
        app.settings.web_dir.mkdir()
        (app.settings.web_dir / "index.html").write_text("<title>Aplomb</title>")
        secret = app.settings.data_dir / "aplomb.sqlite3"
        assert secret.is_file()
        for path in ("/../data/aplomb.sqlite3", "/%2e%2e/data/aplomb.sqlite3", f"/{secret}"):
            answer = app.http.get(path)
            assert "SQLite" not in answer.text
            assert "<title>Aplomb</title>" in answer.text
