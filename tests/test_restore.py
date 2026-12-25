"""The database is lost, damaged, or an older copy comes back: no PDF is lost, and all come back."""

from __future__ import annotations

import shutil

import pytest

from aplomb.errors import AplombError
from tests.support.app import App, running
from tests.support.fake_arxiv import FakeArxiv, Paper, scanned, stamped


def aside(app: App) -> list[dict]:
    return app.http.get("/api/set-aside").json()["pdfs"]


def kept(settings) -> list[str]:
    return sorted(path.name for path in settings.aside_dir.glob("*"))


@pytest.fixture
def papers() -> FakeArxiv:
    return FakeArxiv(
        Paper(pdf=stamped("2401.00001v1")),
        Paper(arxiv_id="hep-th/9901001", pdf=stamped("hep-th/9901001v1")),
    )


@pytest.mark.parametrize("damage", ["lost", "empty", "older"])
def test_the_whole_way_back_with_the_right_database(settings, papers: FakeArxiv, damage: str):
    with running(settings, papers):
        pass
    former = settings.database.read_bytes()
    with running(settings, papers) as app:
        article = app.run("2401.00001")["article_id"]
        app.http.put(f"/api/articles/{article}/page", json={"page": 3})
        content = app.http.get(f"/api/articles/{article}/pdf").content
        assert aside(app) == []
    good = settings.data_dir / "sauvegarde.sqlite3"
    shutil.copy(settings.database, good)

    settings.database.unlink()
    if damage != "lost":
        settings.database.write_bytes(former if damage == "older" else b"")
    for _ in range(3):  # no start removes them
        with running(settings, papers) as app:
            assert app.articles() == []
            (pdf,) = aside(app)
            assert (pdf["reference"], pdf["is_present"]) == ("2401.00001v1", False)
            assert pdf["name"].startswith("arXiv-2401.00001v1-")
            assert app.http.get("/api/set-aside").json()["folder"] == str(
                settings.aside_dir.resolve()
            )
    (file,) = settings.aside_dir.iterdir()
    assert file.read_bytes() == content

    good.replace(settings.database)
    for _ in range(2):
        with running(settings, papers) as app:
            assert app.http.get(f"/api/articles/{article}/pdf").content == content
            assert app.articles()[0]["last_page"] == 3
            assert aside(app) == []


def test_restored_without_any_database(settings, papers: FakeArxiv):
    """The PDF set aside is read again: arXiv may no longer give the same file."""
    with running(settings, papers) as app:
        app.run("2401.00001")
        article = app.run("hep-th/9901001")["article_id"]
        content = app.http.get(f"/api/articles/{article}/pdf").content
    settings.database.unlink()
    papers.papers["hep-th/9901001"].pdf = None
    with running(settings, papers) as app:
        references = [pdf["reference"] for pdf in aside(app)]
        assert references == ["2401.00001v1", "hep-th/9901001v1"]
        job = app.run("hep-th/9901001v1")
        assert (job["state"], job["already_present"]) == ("done", False)
        assert app.http.get(f"/api/articles/{job['article_id']}/pdf").content == content
        assert [pdf["reference"] for pdf in aside(app)] == ["2401.00001v1"]


def test_a_failed_restoration_keeps_the_pdf(settings, papers: FakeArxiv):
    with running(settings, papers) as app:
        app.run("2401.00001")
    settings.database.unlink()
    papers.papers.clear()
    with running(settings, papers) as app:
        before = kept(settings)
        assert app.run("2401.00001v1")["state"] == "failed"
        assert kept(settings) == before != []


def test_a_file_changed_since_is_not_used(settings, papers: FakeArxiv):
    with running(settings, papers) as app:
        app.run("2401.00001")
    settings.database.unlink()
    with running(settings, papers):
        (file,) = settings.aside_dir.iterdir()
    changed = scanned()
    file.write_bytes(changed)
    with running(settings, papers) as app:
        job = app.run("2401.00001v1")
        assert job["state"] == "done"
        (pdf,) = aside(app)
        assert pdf["is_present"]  # said, and still there
    assert file.read_bytes() == changed


def test_a_pdf_that_cannot_be_recognised_is_still_shown(settings, arxiv: FakeArxiv):
    with running(settings, arxiv) as app:
        app.run("2401.00001")  # this one carries no arXiv stamp
    settings.database.unlink()
    with running(settings, arxiv) as app:
        (pdf,) = aside(app)
        assert pdf["reference"] is None
        assert pdf["name"].startswith("non-reconnu-")
        # Asked by its identifier, it takes its place again: the content is the same.
        app.run("2401.00001")
        assert aside(app) == []


def test_deleting_an_article_leaves_what_was_set_aside(settings, papers: FakeArxiv):
    with running(settings, papers) as app:
        app.run("2401.00001")
    settings.database.unlink()
    with running(settings, papers) as app:
        other = app.run("hep-th/9901001")["article_id"]
        app.http.delete(f"/api/articles/{other}")
        assert [pdf["reference"] for pdf in aside(app)] == ["2401.00001v1"]


def test_a_damaged_database_is_explained_and_nothing_moves(settings, papers: FakeArxiv):
    with running(settings, papers) as app:
        app.run("2401.00001")
        files = app.files()
    settings.database.write_bytes(b"not a database" * 500)
    with pytest.raises(AplombError, match="abîmée"), running(settings, papers):
        pass
    assert settings.database.read_bytes() == b"not a database" * 500
    assert all(file.is_file() for file in files)
    assert kept(settings) == []
