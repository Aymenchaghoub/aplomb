"""Import an article and open its PDF."""

from __future__ import annotations

import dataclasses
import hashlib
import threading
import time
from dataclasses import replace
from pathlib import Path

import httpx
import pymupdf
import pytest

from aplomb.errors import AplombError
from tests.support.app import App, running
from tests.support.fake_arxiv import FIXTURE_PDF, FakeArxiv, Paper, scanned, stamped


def test_an_imported_article_can_be_opened(app: App, arxiv: FakeArxiv):
    job = app.run("https://arxiv.org/abs/2401.00001v1")

    assert job["state"] == "done"
    article = app.http.get(f"/api/articles/{job['article_id']}").json()
    assert article["title"] == "Quillon: Gated Relays for Low-Cost Translation"
    assert article["authors"] == ["Ada Fictive", "Bruno Inventé"]
    assert (article["arxiv_id"], article["version"], article["page_count"]) == ("2401.00001", 1, 3)
    pdf = app.http.get(f"/api/articles/{article['id']}/pdf")
    assert pdf.headers["content-type"] == "application/pdf"
    # Opened alone, it is a download: the reader of the browser never parses it.
    assert pdf.headers["content-disposition"] == "attachment"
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
        "https://[arxiv.org/abs/2401.00001",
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
    def test_another_site_cannot_read(self, app: App, headers: dict):
        assert app.http.get("/api/articles", headers=headers).status_code == 403

    @pytest.mark.parametrize("headers", [{"origin": "https://evil.example"}])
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

    def test_a_missing_file_is_missing_and_an_address_opens_the_interface(self, app: App):
        app.settings.web_dir.mkdir()
        (app.settings.web_dir / "index.html").write_text("<title>Aplomb</title>")
        assert app.http.get("/article/4").status_code == 200
        for path in ("/pdfjs/standard_fonts/none.ttf", "/assets/none.js", "/api/none"):
            assert app.http.get(path).status_code == 404


class TestEveryStateIsExplained:
    """Nothing is kept, and the reader knows what happened and what to do."""

    def refused(self, app: App, reference: str, code: str) -> dict:
        job = app.run(reference)
        assert job["state"] == "failed"
        assert job["error"]["code"] == code
        assert app.articles() == []
        assert app.files() == []
        return job["error"]

    def test_unknown_identifier(self, app: App):
        self.refused(app, "2401.09999", "not_found")

    def test_unknown_version(self, app: App):
        self.refused(app, "2401.00001v7", "not_found")

    def test_arxiv_unreachable(self, app: App, arxiv: FakeArxiv):
        arxiv.down = True
        self.refused(app, "2401.00001", "arxiv_unreachable")

    def test_arxiv_busy_for_a_moment(self, app: App, arxiv: FakeArxiv):
        arxiv.busy = 2
        assert app.run("2401.00001")["state"] == "done"

    def test_arxiv_busy_for_long(self, app: App, arxiv: FakeArxiv):
        arxiv.busy = 3
        self.refused(app, "2401.00001", "arxiv_unreachable")
        assert len(arxiv.requests) == 3
        arxiv.down = False
        assert app.run("2401.00001")["state"] == "done"

    def test_record_of_another_article(self, settings):
        with running(settings, FakeArxiv(Paper(answers_as="2401.99999v1"))) as app:
            self.refused(app, "2401.00001", "wrong_article")

    def test_pdf_of_another_article(self, settings):
        with running(settings, FakeArxiv(Paper(pdf=stamped("2401.99999v1")))) as app:
            error = self.refused(app, "2401.00001", "wrong_article")
            assert "2401.99999" in error["message"]

    def test_pdf_of_another_version(self, settings):
        with running(settings, FakeArxiv(Paper(versions=2, pdf=stamped("2401.00001v1")))) as app:
            self.refused(app, "2401.00001v2", "wrong_article")
            assert app.run("2401.00001v1")["state"] == "done"

    def test_scanned_pdf(self, settings):
        with running(settings, FakeArxiv(Paper(pdf=scanned()))) as app:
            self.refused(app, "2401.00001", "no_text")

    @pytest.mark.parametrize("content", [b"%PDF-1.7 broken", b"<html>Not a PDF</html>", b""])
    def test_broken_file(self, settings, content: bytes):
        with running(settings, FakeArxiv(Paper(pdf=content))) as app:
            job = app.run("2401.00001")
            assert job["state"] == "failed"
            assert job["error"]["code"] in {"unreadable_pdf", "arxiv_unexpected"}
            assert app.files() == []

    def test_pdf_with_a_password(self, settings):
        with pymupdf.open(FIXTURE_PDF) as pdf:
            locked = pdf.tobytes(encryption=pymupdf.PDF_ENCRYPT_AES_256, user_pw="x", owner_pw="y")
        with running(settings, FakeArxiv(Paper(pdf=locked))) as app:
            self.refused(app, "2401.00001", "unreadable_pdf")

    def test_file_too_large(self, settings):
        with running(dataclasses.replace(settings, max_pdf_bytes=1000), FakeArxiv(Paper())) as app:
            self.refused(app, "2401.00001", "too_large")

    def test_article_too_long(self, settings):
        with running(dataclasses.replace(settings, max_pages=2), FakeArxiv(Paper())) as app:
            self.refused(app, "2401.00001", "too_long")

    def test_reading_that_never_ends(self, settings):
        with running(dataclasses.replace(settings, reading_timeout=0), FakeArxiv(Paper())) as app:
            self.refused(app, "2401.00001", "reading_too_long")

    def test_withdrawn_version_offers_the_others_without_choosing(self, settings):
        paper = Paper(versions=2, withdrawn=(2,), comment="Withdrawn: a bug in section 3")
        with running(settings, FakeArxiv(paper)) as app:
            error = self.refused(app, "2401.00001", "withdrawn")
            assert error["comment"] == "Withdrawn: a bug in section 3"
            assert error["other_versions"] == [1]

    def test_version_without_pdf(self, settings):
        with running(settings, FakeArxiv(Paper(pdf=None))) as app:
            self.refused(app, "2401.00001", "no_pdf")

    def test_unknown_version_list_does_not_block_the_import(self, app: App, arxiv: FakeArxiv):
        arxiv.oai_down = True
        assert app.run("2401.00001")["state"] == "done"

    def test_import_lost_by_a_restart(self, app: App):
        answer = app.http.get("/api/imports/unknown")
        assert answer.status_code == 404
        assert answer.json()["code"] == "no_import"


def test_a_redirect_cannot_substitute_another_version(settings):
    with running(settings, FakeArxiv(Paper(versions=2, redirects_to="2401.00001v1"))) as app:
        assert app.run("2401.00001v2")["error"]["code"] == "wrong_article"
        assert app.run("2401.00001v1")["state"] == "done"


def test_the_latest_version_wins_when_arxiv_services_disagree(settings):
    with running(settings, FakeArxiv(Paper(versions=3, listed=2))) as app:
        assert app.run("2401.00001")["version"] == 3
        assert app.run("2401.00001v2")["version"] == 2


def test_real_arxiv_answers_are_understood(settings):
    """Answers recorded on arXiv on 24 December 2026, without the abstract."""
    recorded = Path(__file__).parent / "fixtures" / "arxiv"

    def answer(request: httpx.Request) -> httpx.Response:
        if request.url.path == "/api/query":
            return httpx.Response(200, content=(recorded / "record.xml").read_bytes())
        if request.url.host == "oaipmh.arxiv.org":
            return httpx.Response(200, content=(recorded / "versions.xml").read_bytes())
        return httpx.Response(200, content=stamped("1706.03762v7"))

    with running(settings, httpx.MockTransport(answer)) as app:
        article = app.http.get(f"/api/articles/{app.run('1706.03762')['article_id']}").json()
        assert (article["title"], article["version"]) == ("Attention Is All You Need", 7)
        assert (len(article["authors"]), article["authors"][-1]) == (8, "Illia Polosukhin")


def test_two_applications_cannot_share_a_library(settings, arxiv: FakeArxiv):
    with running(settings, arxiv) as app:
        app.run("2401.00001")
        with pytest.raises(AplombError, match="déjà lancé"), running(settings, arxiv):
            pass
        assert len(app.files()) == 1


class TestCancel:
    def test_a_download_can_be_cancelled(self, app: App, arxiv: FakeArxiv):
        arxiv.hold_pdf = threading.Event()
        job = app.start("2401.00001")
        assert app.wait(job["id"], {"download"})["state"] == "download"
        app.http.delete(f"/api/imports/{job['id']}")
        arxiv.hold_pdf.set()
        assert app.wait(job["id"])["state"] == "cancelled"
        assert (app.articles(), app.files()) == ([], [])

    def test_a_waiting_import_never_starts(self, app: App, arxiv: FakeArxiv):
        arxiv.hold_pdf = threading.Event()
        first = app.start("2401.00001")
        app.wait(first["id"], {"download"})
        waiting = app.start("2401.09999")
        assert app.http.delete(f"/api/imports/{waiting['id']}").json()["state"] == "cancelled"
        arxiv.hold_pdf.set()
        assert app.wait(first["id"])["state"] == "done"
        assert app.wait(waiting["id"])["state"] == "cancelled"
        assert not any("2401.09999" in url for _, url in arxiv.requests)

    def test_a_finished_import_stays_finished(self, app: App):
        job = app.run("2401.00001")
        assert app.http.delete(f"/api/imports/{job['id']}").json()["state"] == "done"
        assert len(app.articles()) == 1


def test_a_version_is_imported_once(app: App, arxiv: FakeArxiv):
    first = app.run("2401.00001")
    requests = len(arxiv.requests)
    again = app.run("2401.00001v1")
    assert (again["already_present"], again["article_id"]) == (True, first["article_id"])
    assert len(arxiv.requests) == requests
    assert app.run("2401.00001")["already_present"]
    assert len(app.articles()) == 1


def test_two_versions_are_two_articles(settings):
    with running(settings, FakeArxiv(Paper(versions=2))) as app:
        assert app.run("2401.00001v1")["article_id"] != app.run("2401.00001v2")["article_id"]


def test_the_pdfs_of_a_lost_database_are_kept(settings, arxiv: FakeArxiv):
    with running(settings, arxiv) as app:
        app.run("2401.00001")
        (pdf,) = app.files()
        content = pdf.read_bytes()
    for file in settings.data_dir.glob("aplomb.sqlite3*"):
        file.unlink()
    for _ in range(2):  # and the next start does not remove them either
        with running(settings, arxiv) as app:
            assert app.articles() == []
    (kept,) = settings.aside_dir.iterdir()
    assert kept.read_bytes() == content


@pytest.mark.parametrize("damage", ["empty", "older"])
def test_the_pdfs_missing_from_the_database_are_kept(settings, arxiv: FakeArxiv, damage: str):
    """A copy cut short, or a former database restored without its PDFs."""
    with running(settings, arxiv):
        pass
    database = settings.data_dir / "aplomb.sqlite3"
    former = b"" if damage == "empty" else database.read_bytes()
    with running(settings, arxiv) as app:
        app.run("2401.00001")
        (pdf,) = app.files()
        content = pdf.read_bytes()
    database.write_bytes(former)
    with running(settings, arxiv) as app:
        assert app.articles() == app.files() == []
    (kept,) = settings.aside_dir.iterdir()
    assert kept.read_bytes() == content


def test_a_page_of_another_library_is_refused(settings, tmp_path, arxiv: FakeArxiv):
    """Same address, same numbers: an old tab must not delete the article of another library."""
    with running(settings, arxiv) as app:
        old = app.http.get("/api/articles").headers["x-aplomb-library"]
    other = replace(settings, data_dir=tmp_path / "other")
    with running(other, arxiv) as app:
        article = app.run("2401.00001")["article_id"]
        answer = app.http.delete(f"/api/articles/{article}", headers={"X-Aplomb-Library": old})
        assert (answer.status_code, answer.json()["code"]) == (409, "other_library")
        assert app.articles()
        mine = app.http.get("/api/articles").headers["x-aplomb-library"]
        answer = app.http.delete(f"/api/articles/{article}", headers={"X-Aplomb-Library": mine})
        assert answer.status_code == 204


def test_files_of_an_interrupted_import_are_removed(settings, arxiv: FakeArxiv):
    with running(settings, arxiv):
        pass
    (settings.import_dir / "half.pdf").write_bytes(b"%PDF")
    (settings.pdf_dir / f"{'0' * 64}.pdf").write_bytes(b"%PDF")
    with running(settings, arxiv) as app:
        assert app.files() == []


class TestDelete:
    def test_a_crash_does_not_keep_the_pdf(self, settings, arxiv: FakeArxiv, monkeypatch):
        """The article has left the database, and Aplomb stops before it erases the file."""
        with running(settings, arxiv) as app:
            article_id = app.run("2401.00001")["article_id"]
            with monkeypatch.context() as patch:

                def crash(path: Path, **options) -> None:
                    raise OSError("stopped")

                patch.setattr(Path, "unlink", crash)
                with pytest.raises(OSError, match="stopped"):
                    app.http.delete(f"/api/articles/{article_id}")
            assert app.articles() == []
            assert app.files()
        with running(settings, arxiv):
            assert list(settings.data_dir.rglob("*.pdf")) == []

    def test_an_article_imported_again_after_a_crash_is_kept(
        self, settings, arxiv: FakeArxiv, monkeypatch
    ):
        with running(settings, arxiv) as app:
            article_id = app.run("2401.00001")["article_id"]
            with monkeypatch.context() as patch:
                patch.setattr(Path, "unlink", lambda path, **options: 1 / 0)
                with pytest.raises(ZeroDivisionError):
                    app.http.delete(f"/api/articles/{article_id}")
            app.run("2401.00001")
        with running(settings, arxiv) as app:
            (article,) = app.articles()
            assert app.http.get(f"/api/articles/{article['id']}/pdf").status_code == 200

    def test_everything_is_erased(self, app: App):
        article_id = app.run("2401.00001")["article_id"]
        assert app.http.delete(f"/api/articles/{article_id}").status_code == 204
        assert app.articles() == []
        assert app.files() == []
        for part in ("", "/pdf", "/passages"):
            assert app.http.get(f"/api/articles/{article_id}{part}").status_code == 404
        assert app.http.delete(f"/api/articles/{article_id}").status_code == 404
        for path in app.settings.data_dir.glob("aplomb.sqlite3*"):
            assert b"Quillon" not in path.read_bytes(), path.name

    def test_the_article_can_be_imported_again(self, app: App):
        app.http.delete(f"/api/articles/{app.run('2401.00001')['article_id']}")
        job = app.run("2401.00001")
        assert (job["state"], job["already_present"]) == ("done", False)

    def test_a_pdf_shared_by_two_articles_is_kept(self, settings):
        papers = FakeArxiv(Paper(), Paper(arxiv_id="2401.00002"))
        with running(settings, papers) as app:
            first, second = (app.run(i)["article_id"] for i in ("2401.00001", "2401.00002"))
            app.http.delete(f"/api/articles/{first}")
            assert app.http.get(f"/api/articles/{second}/pdf").status_code == 200

    def test_an_import_of_the_same_pdf_at_the_same_time_keeps_it(self, settings, monkeypatch):
        papers = FakeArxiv(Paper(), Paper(arxiv_id="2401.00002"))
        with running(settings, papers) as app:
            first = app.run("2401.00001")["article_id"]
            unlink = Path.unlink
            deleting = threading.Event()

            def slowly(path: Path, **options) -> None:
                if path.parent == settings.pdf_dir:
                    deleting.set()
                    time.sleep(0.5)
                unlink(path, **options)

            monkeypatch.setattr(Path, "unlink", slowly)
            deletion = threading.Thread(
                target=app.http.app.state.library.delete, args=(first,), daemon=True
            )
            deletion.start()
            assert deleting.wait(5)
            second = app.run("2401.00002")["article_id"]
            deletion.join()
            assert app.http.get(f"/api/articles/{second}/pdf").status_code == 200

    def test_the_browser_keeps_no_copy(self, app: App):
        article_id = app.run("2401.00001")["article_id"]
        for part in ("", "/pdf", "/passages", "/identity"):
            answer = app.http.get(f"/api/articles/{article_id}{part}")
            assert answer.headers["cache-control"] == "no-store"


@pytest.mark.parametrize("pdf, state", [(None, "done"), (b"%PDF-1.4 broken", "failed")])
def test_the_end_of_an_import_is_told_when_nothing_is_left(settings, monkeypatch, pdf, state):
    delete = Path.unlink

    def slow(path: Path, missing_ok: bool = False) -> None:
        if path.parent == settings.import_dir:
            time.sleep(0.5)
        delete(path, missing_ok=missing_ok)

    monkeypatch.setattr(Path, "unlink", slow)
    paper = Paper() if pdf is None else Paper(pdf=pdf)
    with running(settings, FakeArxiv(paper)) as app:
        assert app.run("2401.00001")["state"] == state
        assert list(settings.import_dir.iterdir()) == []
