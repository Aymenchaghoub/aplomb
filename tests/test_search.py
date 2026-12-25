"""Find passages with a French question: what is found, what is refused, what is downloaded."""

from __future__ import annotations

import json
import sqlite3
import threading

import pymupdf
import pytest

from aplomb import encoder as encoders
from aplomb.encoder import Encoder, ModelStore, Reranker
from aplomb.search import contexts, texts_of
from tests.support.app import App, running
from tests.support.fake_arxiv import FakeArxiv, Paper
from tests.support.pages import Page
from tests.support.tiny_encoder import FILES, TINY, FakeHub

LIMITS = "Quelles limites les auteurs reconnaissent-ils ?"


@pytest.fixture
def article(app: App) -> int:
    app.get_encoder()
    return app.run("2401.00001")["article_id"]


@pytest.fixture
def encoder(tmp_path) -> Encoder:
    for name, content in FILES.items():
        (tmp_path / name).write_bytes(content)
    return Encoder(tmp_path, TINY)


class TestSearch:
    def test_a_french_question_finds_the_english_passage(self, app, article):
        found = app.search(article, "Quel est le rôle de la porte ?")
        assert "gate" in found[0]["text"]
        assert found[0]["page"] in (1, 2, 3)
        assert found[0]["rects"]

    def test_it_gives_the_five_closest_passages_and_no_answer(self, app, article):
        found = app.search(article, LIMITS)
        assert len(found) == 5
        assert found[0]["section"] == "4 Limitations"
        assert len({passage["id"] for passage in found}) == 5

    def test_a_table_is_found_by_the_content_of_its_rows(self, app, article):
        assert app.search(article, "score BLEU français allemand coût corpus")[0]["kind"] == "table"

    def test_the_references_are_never_found(self, app, article):
        found = app.search(article, "références")
        assert all(passage["kind"] != "reference" for passage in found)

    def test_only_the_open_article_is_searched(self, settings, hub):
        page = Page()
        page.write(100, 100, "The punctuation of this second invented article is copied slowly.")
        arxiv = FakeArxiv(Paper(), Paper(arxiv_id="2401.00002", pdf=page.pdf.tobytes()))
        with running(settings, arxiv, hub) as app:
            app.get_encoder()
            app.run("2401.00001")
            second = app.run("2401.00002")["article_id"]
            found = app.search(second, "ponctuation")
        assert found
        assert not any("Quillon" in passage["text"] for passage in found)
        assert "second invented article" in found[0]["text"]

    def test_an_article_without_any_sentence_gives_nothing(self, settings, hub):
        with pymupdf.open() as pdf:
            page = pdf.new_page()
            for line in range(40):
                page.insert_text((100, 60 + 16 * line), f"https://example.org/{line}")
            arxiv = FakeArxiv(Paper(pdf=pdf.tobytes()))
        with running(settings, arxiv, hub) as app:
            app.get_encoder()
            assert app.search(app.run("2401.00001")["article_id"], LIMITS) == []

    def test_an_article_imported_before_the_model_is_indexed_too(self, app):
        article = app.run("2401.00001")["article_id"]
        app.get_encoder()
        assert app.search(article, LIMITS)

    def test_the_index_is_kept_after_a_restart_without_network(self, settings, arxiv, hub):
        with running(settings, arxiv, hub) as app:
            app.get_encoder()
            article = app.run("2401.00001")["article_id"]
            before = app.search(article, LIMITS)
        with running(settings, arxiv, FakeHub(down=True)) as app:
            assert app.search(article, LIMITS) == before

    def test_a_search_does_not_wait_for_another_article_being_indexed(self, app, article):
        app.search(article, LIMITS)
        with app.http.app.state.searcher._turn:  # held while an article is being indexed
            assert app.search(article, LIMITS)

    def test_deleting_an_article_deletes_its_index(self, app, article):
        app.search(article, LIMITS)
        app.http.delete(f"/api/articles/{article}")
        with sqlite3.connect(app.settings.database) as database:
            assert database.execute("SELECT count(*) FROM vectors").fetchone() == (0,)
        answer = app.http.post(f"/api/articles/{article}/search", json={"question": LIMITS})
        assert answer.status_code == 404

    @pytest.mark.parametrize("question", ["", "   ", "a" * 2001])
    def test_an_empty_or_huge_question_is_refused(self, app, article, question):
        answer = app.http.post(f"/api/articles/{article}/search", json={"question": question})
        assert answer.status_code == 422

    def test_a_question_too_long_for_the_encoder_is_refused(self, app, article):
        answer = app.http.post(
            f"/api/articles/{article}/search", json={"question": "limites " * 240}
        )
        assert answer.status_code == 200
        answer = app.http.post(f"/api/articles/{article}/search", json={"question": "a " * 900})
        assert answer.json()["code"] == "question_too_long"


def passage(text: str, **fields) -> dict:
    usual = {"kind": "paragraph", "page": 1, "section": None, "table": None}
    return {"text": text, "rects": [[100, 100, 300, 110]]} | usual | fields


def at(top: float, text: str, kind: str = "paragraph") -> dict:
    return passage(
        text, kind=kind, rects=[[100, top, 300, top + 10], [100, top + 12, 200, top + 22]]
    )


class TestContext:
    """What a passage does not say about itself: its section, or the caption of its table."""

    def test_a_passage_is_found_by_the_title_of_its_section(self, settings, hub):
        page = Page()
        page.write(100, 100, "1 Punctuation", size=14, bold=True)
        page.write(100, 130, "They are copied slowly by the people of this second small village.")
        page.write(100, 200, "2 Something else", size=14, bold=True)
        page.write(100, 230, "Nobody knows why the river of this place turns to the left side.")
        with running(settings, FakeArxiv(Paper(pdf=page.pdf.tobytes())), hub) as app:
            app.get_encoder()
            found = app.search(app.run("2401.00001")["article_id"], "ponctuation")
        assert found[0]["section"] == "1 Punctuation"
        assert found[0]["text"].startswith("They are copied")  # the title is not added to the text

    @pytest.mark.parametrize(
        "section, title",
        [
            (None, ""),
            ("Abstract", "Abstract"),
            ("4 Limitations", "Limitations"),
            ("3.2.1 Attention", "Attention"),
            ("A.2 More results", "More results"),
            ("Broader impact", "Broader impact"),
            ("IV Experiments", "Experiments"),
            ("II. Related work", "Related work"),
            ("Xt+1 = A Xt", ""),  # a large formula can be read as a title
        ],
    )
    def test_the_number_of_the_section_is_left_out(self, section, title):
        assert contexts({7: passage("Some text.", section=section)}) == {7: title}

    def test_the_content_of_a_table_not_understood_gets_its_caption(self):
        body = "Horizon 2048 Epochs 10 Minibatch 64 Discount 0.99"
        caption = passage("Table 3: Settings", kind="table", section="A Settings")
        found = contexts({1: passage(body, section="A Settings"), 2: caption})
        assert found[1] == "Table 3: Settings"
        assert contexts({1: caption, 2: passage(body)})[2] == "Table 3: Settings"

    @pytest.mark.parametrize("above", [True, False], ids=["captions above", "captions below"])
    def test_the_closest_caption_is_the_right_one(self, above):
        body = "Horizon 2048 Epochs 10 Minibatch 64"
        first, second = "Table 1: Robots", "Table 2: Games"
        if above:
            order = [(100, first), (130, body), (200, second), (230, body)]
        else:
            order = [(100, body), (130, first), (200, body), (230, second)]
        page = {
            place: at(top, text, "paragraph" if text == body else "table")
            for place, (top, text) in enumerate(order)
        }
        found = contexts(page)
        bodies = [place for place, (_, text) in enumerate(order) if text == body]
        assert [found[place] for place in bodies] == [first, second]

    def test_a_table_not_understood_is_found_by_its_caption(self, settings, hub):
        page = Page()
        page.write(100, 100, "Table 1: Punctuation")
        for line, words in enumerate(
            ["speed of copy 12", "number of people 40", "small village 7"]
        ):
            page.write(100, 124 + 12 * line, words)
        page.write(100, 230, "Nobody knows why the river of this place turns to the left side.")
        with running(settings, FakeArxiv(Paper(pdf=page.pdf.tobytes())), hub) as app:
            app.get_encoder()
            found = app.search(app.run("2401.00001")["article_id"], "ponctuation")
        assert ["Punctuation" in one["text"] for one in found[:2]] == [True, False]
        assert found[1]["text"].startswith("speed of copy 12")

    @pytest.mark.parametrize(
        "body, caption",
        [
            ("Table 3 gives the settings used in all the 7 tasks.", {}),  # a sentence
            ("Horizon 2048 Epochs 10 Minibatch 64", {"page": 2}),
            ("Horizon 2048 Epochs 10 Minibatch 64", {"table": {"columns": [], "rows": [{}]}}),
            ("Horizon 2048 Epochs 10 Minibatch 64", {"kind": "caption"}),
        ],
    )
    def test_no_other_passage_gets_a_caption(self, body, caption):
        near = passage("Table 3: Settings", **{"kind": "table"} | caption)
        assert contexts({1: passage(body, section="2 Tasks"), 2: near})[1] == "Tasks"

    def test_the_context_never_makes_a_text_too_long(self, encoder):
        text = " ".join(["word"] * 505)
        parts = list(texts_of(passage(text), encoder, "A title of six words here"))
        assert parts == [text]
        assert list(texts_of(passage("word"), encoder, "A title")) == ["A title. word"]

    def test_an_index_made_without_the_titles_is_made_again(self, app, article):
        before = app.search(article, LIMITS)
        with sqlite3.connect(app.settings.database) as database:
            database.execute("UPDATE vectors SET encoder = ?", (TINY.key,))
        assert app.search(article, LIMITS) == before
        with sqlite3.connect(app.settings.database) as database:
            keys = {key for (key,) in database.execute("SELECT DISTINCT encoder FROM vectors")}
        assert len(keys) == 1 and TINY.key not in keys


class TestNothingIsCut:
    """Every word of a passage is compared, however long the passage is."""

    @pytest.mark.parametrize("words", [10, 509, 510, 511, 2000])
    def test_a_long_passage_gives_several_texts(self, encoder, words):
        text = " ".join(f"word{i}" for i in range(words))
        texts = list(texts_of({"text": text, "table": None}, encoder))
        assert " ".join(texts) == text
        assert all(encoder.fits(part) for part in texts)

    def test_a_long_table_repeats_its_caption_and_keeps_every_cell(self, encoder):
        rows = [
            {"label": f"row{i}", "cells": [{"column": 0, "text": f"{i}.5"}]} for i in range(400)
        ]
        table = {"columns": [{"group": "", "name": "score"}], "rows": rows}
        caption = "Table 1: scores"
        texts = list(texts_of({"text": caption, "table": table}, encoder))
        assert texts[0] == caption
        assert all(text.startswith(caption) and encoder.fits(text) for text in texts)
        lines = [line for text in texts[1:] for line in text.split("\n")[1:]]
        assert lines == [f"row{i}: score {i}.5" for i in range(400)]

    def test_the_encoder_refuses_what_it_would_have_to_cut(self, encoder):
        with pytest.raises(ValueError, match="tokens"):
            encoder.passages(["word " * 600])

    def test_the_order_and_the_neighbours_change_nothing(self, encoder):
        texts = ["limites", "porte " * 300, "corpus français", "allemand"]
        together = encoder.passages(texts)
        for text, vector in zip(texts, together, strict=True):
            assert vector == pytest.approx(encoder.passages([text])[0], abs=1e-6)


class TestQuestions:
    def test_the_last_question_comes_first_and_is_kept_once(self, app, article):
        for question in (LIMITS, "Quel corpus ?", LIMITS):
            app.search(article, question)
        kept = app.http.get(f"/api/articles/{article}/questions").json()
        assert [question["text"] for question in kept] == [LIMITS, "Quel corpus ?"]

    def test_a_refused_question_is_not_kept(self, app, article):
        app.http.post(f"/api/articles/{article}/search", json={"question": "mot " * 600})
        assert app.http.get(f"/api/articles/{article}/questions").json() == []

    def test_a_forgotten_question_leaves_the_disk(self, app, article):
        app.search(article, "Où est le secret zanzibar ?")
        kept = app.http.get(f"/api/articles/{article}/questions").json()
        address = f"/api/articles/{article}/questions/{kept[0]['id']}"
        assert app.http.delete(address).status_code == 204
        assert app.http.delete(address).status_code == 204, "forgetting twice is not an error"
        assert app.http.get(f"/api/articles/{article}/questions").json() == []
        for path in app.settings.data_dir.glob("aplomb.sqlite3*"):
            assert b"zanzibar" not in path.read_bytes(), path.name

    def test_an_old_page_cannot_forget_a_newer_question(self, app, article):
        app.search(article, LIMITS)
        (shown,) = app.http.get(f"/api/articles/{article}/questions").json()
        app.http.delete(f"/api/articles/{article}/questions/{shown['id']}")
        app.search(article, "Quel corpus ?")
        app.http.delete(f"/api/articles/{article}/questions/{shown['id']}")
        kept = app.http.get(f"/api/articles/{article}/questions").json()
        assert [question["text"] for question in kept] == ["Quel corpus ?"]

    def test_a_question_belongs_to_its_article(self, settings, hub):
        papers = FakeArxiv(Paper(), Paper(arxiv_id="2401.00002"))
        with running(settings, papers, hub) as app:
            app.get_encoder()
            first, second = (app.run(i)["article_id"] for i in ("2401.00001", "2401.00002"))
            app.search(first, LIMITS)
            kept = app.http.get(f"/api/articles/{first}/questions").json()
            assert app.http.get(f"/api/articles/{second}/questions").json() == []
            app.http.delete(f"/api/articles/{second}/questions/{kept[0]['id']}")
            assert app.http.get(f"/api/articles/{first}/questions").json() == kept
            app.http.delete(f"/api/articles/{first}")
            assert app.http.get(f"/api/articles/{first}/questions").status_code == 404


class TestDownload:
    def test_the_size_and_the_source_are_known_before(self, app, hub):
        status = app.http.get("/api/encoder").json()
        assert status["state"] == "absent"
        assert status["total"] == sum(len(content) for content in FILES.values())
        assert status["source"] == "huggingface.co"
        assert hub.requests == []

    def test_reading_works_without_the_model(self, app):
        article = app.run("2401.00001")["article_id"]
        assert app.http.get(f"/api/articles/{article}/pdf").status_code == 200
        answer = app.http.post(f"/api/articles/{article}/search", json={"question": LIMITS})
        assert answer.status_code == 503
        assert answer.json()["code"] == "no_encoder"

    def test_it_is_downloaded_once(self, settings, arxiv, hub):
        with running(settings, arxiv, hub) as app:
            assert app.get_encoder()["state"] == "ready"
            count = len(hub.requests)
            assert app.get_encoder()["state"] == "ready"
        with running(settings, arxiv, hub) as app:
            assert app.http.get("/api/encoder").json()["state"] == "ready"
        assert len(hub.requests) == count

    @pytest.mark.parametrize(
        "change", [lambda c: c[:-1], lambda c: c + b" ", lambda c: b"x" * len(c)]
    )
    def test_an_incomplete_or_changed_file_is_refused(self, app, hub, change):
        hub.files["model.onnx"] = change(hub.files["model.onnx"])
        status = app.get_encoder()
        assert status["state"] == "absent"
        assert "pas le modèle attendu" in status["error"]
        assert not any(path.is_file() for path in app.settings.model_dir.rglob("*"))

    @pytest.mark.parametrize(
        "storage", ["https://evil.example", "http://cdn.hf.co", "https://evilhf.co"]
    )
    def test_a_redirect_to_another_site_is_refused(self, app, hub, storage):
        hub.storage = storage
        assert app.get_encoder()["state"] == "absent"
        assert all(url.startswith("https://huggingface.co/") for url in hub.requests)

    def test_no_network_is_explained_and_can_be_tried_again(self, app, hub):
        hub.down = True
        assert "connexion" in app.get_encoder()["error"]
        hub.down = False
        assert app.get_encoder() | {"error": None, "state": "ready"} == app.get_encoder()

    def test_it_can_be_cancelled(self, app, hub):
        hub.hold = threading.Event()
        app.http.post("/api/encoder")
        threading.Timer(0.2, hub.hold.set).start()
        status = app.http.delete("/api/encoder").json()
        assert (status["state"], status["error"]) == ("absent", None)
        assert not any(path.is_file() for path in app.settings.model_dir.rglob("*"))

    def test_a_file_changed_on_disk_is_refused_before_its_use(self, settings, arxiv, hub):
        with running(settings, arxiv, hub) as app:
            app.get_encoder()
        path = next(settings.model_dir.rglob("model.onnx"))
        path.write_bytes(path.read_bytes()[:-1] + b"x")
        store = ModelStore(settings.model_dir, TINY, hub)
        with pytest.raises(Exception, match="ont été modifiés"):
            store.encoder()
        assert store.status()["state"] == "absent"
        store.close()

    def test_the_page_never_receives_a_local_path(self, app):
        app.get_encoder()
        assert str(app.settings.data_dir) not in json.dumps(app.http.get("/api/encoder").json())


def test_the_second_reading_never_mixes_two_texts(tmp_path, monkeypatch):
    """The network is compressed: beside other texts, the same text would get another score."""
    for name, content in FILES.items():
        (tmp_path / name).write_bytes(content)
    sizes = []
    run = encoders._run
    monkeypatch.setattr(
        encoders, "_run", lambda session, batch: sizes.append(len(batch)) or run(session, batch)
    )
    texts = ["limites", "porte corpus", "allemand " * 40, "une autre porte", "coût"]
    scores = Reranker(tmp_path, TINY).scores("limites de la porte", texts)
    assert len(scores) == len(texts)
    assert sizes == [1] * len(texts)
