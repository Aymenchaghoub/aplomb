"""The library: articles kept on this machine, with their PDF."""

from __future__ import annotations

import fcntl
import hashlib
import json
import logging
import os
import re
import shutil
import sqlite3
import threading
from collections.abc import Iterator
from concurrent.futures import ThreadPoolExecutor
from contextlib import contextmanager
from pathlib import Path

from aplomb.arxiv import Record, Reference, Version, now, parse_reference
from aplomb.config import Settings
from aplomb.db import Database
from aplomb.errors import AplombError, NotFoundError
from aplomb.pdf.reading import Reading, stamp_in_child

log = logging.getLogger(__name__)
TRACE_DAYS = 30
# « arXiv-1706.03762v7-3f2a….pdf »: the article for the reader, then the start of the SHA-256.
_SET_ASIDE = re.compile(r"arXiv-(?P<reference>.+)-(?P<sha256>[0-9a-f]{12})\.pdf")


def _article(row: sqlite3.Row) -> dict:
    return {
        "id": row["id"],
        "arxiv_id": row["arxiv_id"],
        "version": row["version"],
        "title": row["title"],
        "authors": json.loads(row["authors"]),
        "version_date": json.loads(row["identity"])["record"]["version_date"],
        "page_count": row["page_count"],
        "sha256": row["sha256"],
        "imported_at": row["imported_at"],
        "last_page": row["last_page"],
        "opened_at": row["opened_at"],
    }


_VERSIONS = ("versions", "versions_checked_at")


def _consulted(record: Record, versions: list[Version] | None) -> dict:
    """The two arXiv services answer apart: each answer keeps its own date."""
    today = now()
    return {
        "record": record.as_dict(),
        "record_checked_at": today,
        "versions": [vars(version) for version in versions] if versions else None,
        "versions_checked_at": today if versions else None,
    }


class Library:
    def __init__(self, settings: Settings) -> None:
        self.settings = settings
        settings.data_dir.mkdir(parents=True, exist_ok=True)
        self._lock = _lock(settings.data_dir / "lock")
        self._files = threading.Lock()  # a stored PDF and its article change together
        try:
            self._open()
        except sqlite3.DatabaseError as error:
            self._lock.close()
            if isinstance(error, sqlite3.OperationalError):  # locked, disk full
                raise
            raise AplombError(
                "damaged_library",
                f"La base de ta bibliothèque est abîmée : {settings.database}. Aucun PDF n’a "
                "été effacé. Remplace ce fichier par une sauvegarde, ou déplace-le ailleurs pour "
                "repartir d’une bibliothèque vide : tes PDF pourront y être restaurés.",
            ) from error

    def _open(self) -> None:
        settings = self.settings
        self.db = Database(settings.database)
        settings.pdf_dir.mkdir(parents=True, exist_ok=True)
        # Whatever an interrupted import left behind belongs to no article.
        shutil.rmtree(settings.import_dir, ignore_errors=True)
        settings.import_dir.mkdir(parents=True)
        with self.db.connect() as connection:
            self.name: str = connection.execute("SELECT name FROM library").fetchone()[0]
        self._erase_deleted()
        self._bring_back()
        self._set_aside()

    def close(self) -> None:
        self._lock.close()

    def _pdf(self, sha256: str) -> Path:
        """The name comes from the content, never from arXiv or from the reader."""
        return self.settings.pdf_dir / f"{sha256}.pdf"

    def _erase_deleted(self) -> None:
        """A stop between the deletion of an article and the one of its file: finish it."""
        with self.db.connect() as connection:
            for (sha256,) in connection.execute("SELECT sha256 FROM erased").fetchall():
                self._pdf(sha256).unlink(missing_ok=True)
            connection.execute("DELETE FROM erased")

    def _set_aside(self) -> None:
        """PDFs that the database does not know: it was lost, damaged, or an older copy came back.

        They are kept, out of the way. Only the reader deletes an article.
        """
        known = self._known()
        unknown = [p for p in self.settings.pdf_dir.glob("*.pdf") if p.stem not in known]
        if not unknown:
            return
        folder = self.settings.aside_dir
        folder.mkdir(exist_ok=True)
        with ThreadPoolExecutor(max_workers=4) as pool:
            for path, name in zip(unknown, pool.map(self._readable_name, unknown), strict=True):
                path.replace(folder / name)
        log.warning("%d PDF without an article, moved to %s", len(unknown), folder)

    def _known(self) -> set[str]:
        with self.db.connect() as connection:
            return {row[0] for row in connection.execute("SELECT sha256 FROM articles")}

    def _readable_name(self, pdf: Path) -> str:
        stamp = stamp_in_child(pdf, self.settings.reading_memory)
        try:
            # What a PDF says becomes a file name only if it is an arXiv identifier.
            article = f"arXiv-{str(parse_reference(stamp or '')).replace('/', '_')}"
        except AplombError:
            article = "non-reconnu"
        return f"{article}-{file_sha256(pdf)[:12]}.pdf"

    def _bring_back(self) -> None:
        """The right database is there again, or the article was restored: its PDF comes back."""
        known = self._known()
        for path in self.settings.aside_dir.glob("*.pdf"):
            sha256 = file_sha256(path)
            target = self._pdf(sha256)
            if sha256 in known and (not target.exists() or file_sha256(target) == sha256):
                path.replace(target)

    def set_aside(self) -> dict:
        """The PDFs without an article, for the reader to restore or to delete."""
        pdfs = []
        for path in sorted(self.settings.aside_dir.glob("*.pdf")):
            reference = _reference_of(path)
            pdfs.append(
                {
                    "name": path.name,
                    "reference": str(reference) if reference else None,
                    "is_present": bool(reference and self.find(reference)),
                }
            )
        return {"folder": str(self.settings.aside_dir.resolve()), "pdfs": pdfs}

    def find_set_aside(self, reference: Reference) -> Path | None:
        """The PDF set aside for this version, only if it is still the one that was imported."""
        for path in self.settings.aside_dir.glob("arXiv-*.pdf"):
            if _reference_of(path) == reference:
                if file_sha256(path).startswith(_SET_ASIDE.fullmatch(path.name)["sha256"]):
                    return path
        return None

    @contextmanager
    def _row(self, article_id: int) -> Iterator[tuple[sqlite3.Connection, sqlite3.Row]]:
        with self.db.connect() as connection:
            row = connection.execute(
                "SELECT * FROM articles WHERE id = ?", (article_id,)
            ).fetchone()
            if row is None:
                raise NotFoundError("no_article", "Cet article n’est plus dans ta bibliothèque.")
            yield connection, row

    def articles(self) -> list[dict]:
        with self.db.connect() as connection:
            rows = connection.execute("SELECT * FROM articles ORDER BY imported_at DESC, id DESC")
            return [_article(row) for row in rows]

    def article(self, article_id: int) -> dict:
        with self._row(article_id) as (_, row):
            return _article(row)

    def find(self, reference: Reference) -> dict | None:
        if reference.version is None:
            return None
        with self.db.connect() as connection:
            row = connection.execute(
                "SELECT * FROM articles WHERE arxiv_id = ? AND version = ?",
                (reference.arxiv_id, reference.version),
            ).fetchone()
        return _article(row) if row else None

    def pdf(self, article_id: int) -> Path:
        """The stored PDF, only if it is still the imported one."""
        with self._row(article_id) as (_, row):
            path = self._pdf(row["sha256"])
        if not path.is_file() or file_sha256(path) != row["sha256"]:
            raise AplombError(
                "pdf_changed",
                "Le PDF enregistré a été modifié ou a disparu. Supprime cet article, "
                "puis importe-le de nouveau.",
            )
        return path

    def add(
        self, record: Record, versions: list[Version] | None, pdf: Path, reading: Reading
    ) -> tuple[int, bool]:
        """Store everything in one transaction. Return the article and whether it is new."""
        with self._files:
            added = self._add(record, versions, pdf, reading)
            self._bring_back()
            return added

    def _add(
        self, record: Record, versions: list[Version] | None, pdf: Path, reading: Reading
    ) -> tuple[int, bool]:
        sha256 = file_sha256(pdf)
        identity = {"stamp": reading.stamp, **_consulted(record, versions)}
        target = self._pdf(sha256)
        is_new_file = not target.exists()
        size = pdf.stat().st_size
        try:
            with self.db.connect() as connection:
                present = connection.execute(
                    "SELECT id FROM articles WHERE arxiv_id = ? AND version = ?",
                    (record.arxiv_id, record.version),
                ).fetchone()
                if present:
                    return present["id"], False
                article_id = connection.execute(
                    "INSERT INTO articles (arxiv_id, version, title, authors, abstract,"
                    " page_count, sha256, size, imported_at, identity)"
                    " VALUES (?, ?, ?, ?, ?, ?, ?, ?, ?, ?)",
                    (
                        record.arxiv_id,
                        record.version,
                        record.title,
                        json.dumps(record.authors, ensure_ascii=False),
                        record.abstract,
                        reading.page_count,
                        sha256,
                        size,
                        now(),
                        json.dumps(identity, ensure_ascii=False),
                    ),
                ).lastrowid
                connection.executemany(
                    "INSERT INTO passages (article_id, page, kind, text, content)"
                    " VALUES (?, ?, ?, ?, ?)",
                    (
                        (article_id, p["page"], p["kind"], p["text"], json.dumps(p))
                        for p in reading.passages
                    ),
                )
                connection.execute("DELETE FROM erased WHERE sha256 = ?", (sha256,))
                os.replace(pdf, target)
        except BaseException:
            if is_new_file:
                target.unlink(missing_ok=True)
            raise
        return article_id, True

    def passages(self, article_id: int) -> list[dict]:
        """Passages in reading order, with their place in the coordinates of the PDF."""
        with self._row(article_id) as (connection, _):
            rows = connection.execute(
                "SELECT id, content FROM passages WHERE article_id = ? ORDER BY id", (article_id,)
            )
            return [{"id": row["id"], **json.loads(row["content"])} for row in rows]

    def questions(self, article_id: int) -> list[dict]:
        """The questions asked on this article, the last one first."""
        with self._row(article_id) as (connection, _):
            rows = connection.execute(
                "SELECT id, text, asked_at FROM questions WHERE article_id = ? ORDER BY id DESC",
                (article_id,),
            )
            return [dict(row) for row in rows]

    def remember_question(self, article_id: int, text: str) -> None:
        with self._row(article_id) as (connection, _):
            connection.execute(
                # Asked again, a question takes a new number: the highest one is the last asked.
                "INSERT OR REPLACE INTO questions (article_id, text, asked_at) VALUES (?, ?, ?)",
                (article_id, text, now()),
            )

    def keep_question(self, article_id: int, text: str) -> None:
        """An answer belongs to a question of the thread: this one is there, wherever it is."""
        with self._row(article_id) as (connection, _):
            connection.execute(
                "INSERT OR IGNORE INTO questions (article_id, text, asked_at) VALUES (?, ?, ?)",
                (article_id, text, now()),
            )

    @staticmethod
    def _check_asked(connection: sqlite3.Connection, article_id: int, text: str) -> None:
        """A question forgotten while its answer was written takes the answer with it."""
        if not connection.execute(
            "SELECT 1 FROM questions WHERE article_id = ? AND text = ?", (article_id, text)
        ).fetchone():
            raise NotFoundError("no_question", "Cette question a été oubliée.")

    def forget_question(self, article_id: int, question_id: int) -> str | None:
        """The text of the question that was forgotten, if there was one."""
        with self._row(article_id) as (connection, _):
            place = "WHERE id = ? AND article_id = ?"
            row = connection.execute(
                f"SELECT text FROM questions {place}", (question_id, article_id)
            ).fetchone()
            if row is None:
                return None
            connection.execute(f"DELETE FROM questions {place}", (question_id, article_id))
            for table in ("answers", "traces"):  # what was written for it goes with it
                connection.execute(
                    f"DELETE FROM {table} WHERE article_id = ? AND question = ?",
                    (article_id, row["text"]),
                )
            return row["text"]

    def setting(self, name: str) -> str | None:
        with self.db.connect() as connection:
            row = connection.execute("SELECT value FROM settings WHERE name = ?", (name,))
            found = row.fetchone()
        return found["value"] if found else None

    def set_setting(self, name: str, value: str) -> None:
        with self.db.connect() as connection:
            connection.execute("INSERT OR REPLACE INTO settings VALUES (?, ?)", (name, value))

    def save_answer(self, article_id: int, question: str, model: str, answer: dict) -> None:
        with self._row(article_id) as (connection, _):
            self._check_asked(connection, article_id, question)
            connection.execute(
                "INSERT OR REPLACE INTO answers (article_id, question, model, written_at, content)"
                " VALUES (?, ?, ?, ?, ?)",
                (article_id, question, model, now(), json.dumps(answer, ensure_ascii=False)),
            )

    def answer(self, article_id: int, question: str) -> dict | None:
        """The last answer written for a question, with the passages it was written from."""
        with self._row(article_id) as (connection, _):
            row = connection.execute(
                "SELECT * FROM answers WHERE article_id = ? AND question = ?",
                (article_id, " ".join(question.split())),
            ).fetchone()
        if row is None:
            return None
        answer = json.loads(row["content"])
        wanted = set(answer["passage_ids"])
        wanted |= {claim["other"]["passage_id"] for claim in answer["claims"] if claim["other"]}
        return {
            "question": row["question"],
            "model": row["model"],
            "written_at": row["written_at"],
            **answer,
            "passages": [p for p in self.passages(article_id) if p["id"] in wanted],
        }

    def save_trace(self, article_id: int, trace: dict) -> None:
        """What the model wrote, false values included. Never shown, and kept 30 days."""
        with self._row(article_id) as (connection, _):
            self._check_asked(connection, article_id, trace["question"])
            connection.execute(
                "INSERT INTO traces (article_id, question, written_at, content)"
                " VALUES (?, ?, ?, ?)",
                (article_id, trace["question"], now(), json.dumps(trace, ensure_ascii=False)),
            )
        self.forget_old_traces()

    def forget_old_traces(self) -> None:
        with self.db.connect() as connection:
            connection.execute(
                "DELETE FROM traces WHERE julianday(written_at) < julianday('now', ?)",
                (f"-{TRACE_DAYS} days",),
            )

    def is_indexed(self, article_id: int, encoder: str) -> bool:
        return bool(self._vectors(article_id, encoder, "1", "LIMIT 1"))

    def vectors(self, article_id: int, encoder: str) -> list[tuple[int, bytes]]:
        return self._vectors(article_id, encoder, "vectors.passage_id, vectors.vector")

    def _vectors(self, article_id: int, encoder: str, columns: str, end: str = "") -> list:
        with self._row(article_id) as (connection, _):
            rows = connection.execute(
                f"SELECT {columns} FROM vectors JOIN passages ON passages.id = passage_id"
                f" WHERE article_id = ? AND encoder = ? ORDER BY vectors.id {end}",
                (article_id, encoder),
            )
            return [tuple(row) for row in rows]

    def save_vectors(self, article_id: int, encoder: str, rows: list[tuple[int, bytes]]) -> None:
        """All the vectors of an article at once, instead of those of any other encoder."""
        with self._row(article_id) as (connection, _):
            connection.execute(
                "DELETE FROM vectors WHERE passage_id IN"
                " (SELECT id FROM passages WHERE article_id = ?)",
                (article_id,),
            )
            connection.executemany(
                "INSERT INTO vectors (passage_id, encoder, vector) VALUES (?, ?, ?)",
                ((passage_id, encoder, vector) for passage_id, vector in rows),
            )

    def identity(self, article_id: int) -> dict:
        """What arXiv and the PDF say about the article, each with its date of consultation."""
        with self._row(article_id) as (_, row):
            return {**_article(row), "identity": json.loads(row["identity"])}

    def update_identity(
        self, article_id: int, record: Record, versions: list[Version] | None
    ) -> dict:
        """Replace what was consulted again, and only that."""
        with self._row(article_id) as (connection, row):
            identity = json.loads(row["identity"]) | _consulted(record, versions)
            if versions is None:
                identity |= {k: json.loads(row["identity"])[k] for k in _VERSIONS}
            connection.execute(
                "UPDATE articles SET identity = ? WHERE id = ?",
                (json.dumps(identity, ensure_ascii=False), article_id),
            )
        return self.identity(article_id)

    def delete(self, article_id: int) -> None:
        """Erase the article and everything attached to it: PDF, passages, reading position."""
        with self._files:
            with self._row(article_id) as (connection, row):
                connection.execute("DELETE FROM articles WHERE id = ?", (article_id,))
                shared = connection.execute(
                    "SELECT 1 FROM articles WHERE sha256 = ?", (row["sha256"],)
                ).fetchone()
                if not shared:
                    connection.execute("INSERT OR IGNORE INTO erased VALUES (?)", (row["sha256"],))
            # A crash here leaves a file without article: it is erased at the next start.
            if not shared:
                self._pdf(row["sha256"]).unlink(missing_ok=True)
                with self.db.connect() as connection:
                    connection.execute("DELETE FROM erased WHERE sha256 = ?", (row["sha256"],))

    def remember_page(self, article_id: int, page: int) -> dict:
        with self._row(article_id) as (connection, row):
            if not 1 <= page <= row["page_count"]:
                raise AplombError("invalid_page", "Cette page n’existe pas dans l’article.")
            connection.execute(
                "UPDATE articles SET last_page = ?, opened_at = ? WHERE id = ?",
                (page, now(), article_id),
            )
        return self.article(article_id)


def _reference_of(path: Path) -> Reference | None:
    match = _SET_ASIDE.fullmatch(path.name)
    try:
        return parse_reference(match["reference"].replace("_", "/")) if match else None
    except AplombError:
        return None


def _lock(path: Path):
    """Two applications on the same library would clean up each other's files."""
    file = path.open("w")
    try:
        fcntl.flock(file, fcntl.LOCK_EX | fcntl.LOCK_NB)
    except OSError as error:
        file.close()
        raise AplombError(
            "already_running",
            "Aplomb est déjà lancé avec cette bibliothèque. Ferme l’autre avant de recommencer.",
        ) from error
    return file


def file_sha256(path: Path) -> str:
    with path.open("rb") as file:
        return hashlib.file_digest(file, "sha256").hexdigest()
