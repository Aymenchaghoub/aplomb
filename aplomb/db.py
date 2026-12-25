"""SQLite storage. One file, one migration list, foreign keys always enforced."""

from __future__ import annotations

import sqlite3
import threading
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

# Append only: the position in the list is the schema version.
MIGRATIONS = [
    """
    CREATE TABLE articles (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        arxiv_id TEXT NOT NULL,
        version INTEGER NOT NULL,
        title TEXT NOT NULL,
        authors TEXT NOT NULL,
        abstract TEXT NOT NULL,
        page_count INTEGER NOT NULL,
        sha256 TEXT NOT NULL,
        size INTEGER NOT NULL,
        imported_at TEXT NOT NULL,
        last_page INTEGER NOT NULL DEFAULT 1,
        opened_at TEXT,
        identity TEXT NOT NULL,
        UNIQUE (arxiv_id, version)
    );
    """,
    """
    CREATE TABLE passages (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        article_id INTEGER NOT NULL REFERENCES articles (id) ON DELETE CASCADE,
        page INTEGER NOT NULL,
        kind TEXT NOT NULL,
        text TEXT NOT NULL,
        content TEXT NOT NULL
    );
    CREATE INDEX passages_by_article ON passages (article_id);
    """,
    """
    CREATE TABLE vectors (
        id INTEGER PRIMARY KEY,
        passage_id INTEGER NOT NULL REFERENCES passages (id) ON DELETE CASCADE,
        encoder TEXT NOT NULL,
        vector BLOB NOT NULL
    );
    CREATE INDEX vectors_by_passage ON vectors (passage_id);
    """,
    """
    CREATE TABLE questions (
        id INTEGER PRIMARY KEY,
        article_id INTEGER NOT NULL REFERENCES articles (id) ON DELETE CASCADE,
        text TEXT NOT NULL,
        asked_at TEXT NOT NULL,
        UNIQUE (article_id, text)
    );
    """,
    # A number given twice would let an old tab forget another question than the one it shows.
    """
    CREATE TABLE questions_kept (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        article_id INTEGER NOT NULL REFERENCES articles (id) ON DELETE CASCADE,
        text TEXT NOT NULL,
        asked_at TEXT NOT NULL,
        UNIQUE (article_id, text)
    );
    INSERT INTO questions_kept SELECT id, article_id, text, asked_at FROM questions;
    DROP TABLE questions;
    ALTER TABLE questions_kept RENAME TO questions;
    """,
    # Two libraries may be served in turn at the same address, with the same article numbers.
    """
    CREATE TABLE library (name TEXT NOT NULL);
    INSERT INTO library VALUES (lower(hex(randomblob(16))));
    """,
    """
    CREATE TABLE settings (name TEXT PRIMARY KEY, value TEXT NOT NULL);
    CREATE TABLE answers (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        article_id INTEGER NOT NULL REFERENCES articles (id) ON DELETE CASCADE,
        question TEXT NOT NULL,
        model TEXT NOT NULL,
        written_at TEXT NOT NULL,
        content TEXT NOT NULL,
        UNIQUE (article_id, question)
    );
    CREATE TABLE traces (
        id INTEGER PRIMARY KEY AUTOINCREMENT,
        article_id INTEGER NOT NULL REFERENCES articles (id) ON DELETE CASCADE,
        question TEXT NOT NULL,
        written_at TEXT NOT NULL,
        content TEXT NOT NULL
    );
    CREATE INDEX traces_by_article ON traces (article_id);
    """,
    # The answers kept until now may hold sentences that the control no longer accepts.
    """
    DELETE FROM answers;
    """,
    # The PDFs of deleted articles, until their file is erased too.
    """
    CREATE TABLE erased (sha256 TEXT PRIMARY KEY);
    """,
    # The control changed again: a unit or a second value kept until now may be a wrong one.
    """
    DELETE FROM answers;
    """,
]


class Database:
    def __init__(self, path: Path) -> None:
        self.path = path
        self._turn = threading.RLock()
        path.parent.mkdir(parents=True, exist_ok=True)
        with self.connect() as connection:
            self._migrate(connection)

    @contextmanager
    def connect(self) -> Iterator[sqlite3.Connection]:
        """One operation at a time. Commit on success, roll back on any error."""
        with self._turn:
            yield from self._transaction()

    def _transaction(self) -> Iterator[sqlite3.Connection]:
        connection = sqlite3.connect(self.path, timeout=10, isolation_level=None)
        connection.row_factory = sqlite3.Row
        connection.execute("PRAGMA foreign_keys = ON")
        # A deleted article must not stay readable in the free pages of the file.
        connection.execute("PRAGMA secure_delete = ON")
        try:
            connection.execute("BEGIN")
            yield connection
            if connection.in_transaction:
                connection.execute("COMMIT")
        except BaseException:
            if connection.in_transaction:
                connection.execute("ROLLBACK")
            raise
        finally:
            connection.close()

    def _migrate(self, connection: sqlite3.Connection) -> None:
        current = connection.execute("PRAGMA user_version").fetchone()[0]
        if current > len(MIGRATIONS):
            raise RuntimeError(
                "Cette bibliothèque vient d’une version plus récente d’Aplomb. "
                "Mets Aplomb à jour avant de l’ouvrir."
            )
        for number, script in enumerate(MIGRATIONS[current:], current + 1):
            for statement in script.split(";\n"):
                if statement.strip():
                    connection.execute(statement)
            connection.execute(f"PRAGMA user_version = {number}")
