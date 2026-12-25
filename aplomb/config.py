"""Settings, read from the environment. Every value has a default that works offline."""

from __future__ import annotations

import os
from dataclasses import dataclass, field
from pathlib import Path


def _env(name: str, default: str) -> str:
    return os.environ.get(f"APLOMB_{name}") or default


@dataclass(frozen=True)
class Settings:
    data_dir: Path = field(default_factory=lambda: Path(_env("DATA", "data/aplomb")))
    web_dir: Path = field(default_factory=lambda: Path(_env("WEB", "web/dist")))
    # arXiv asks for one request at a time and three seconds between two requests.
    # https://info.arxiv.org/help/api/tou.html
    arxiv_delay: float = 3.0
    arxiv_timeout: float = 30.0
    max_pdf_bytes: int = 80 * 1024 * 1024
    max_pages: int = 400
    reading_timeout: float = 180.0
    reading_memory: int = 2 * 1024**3

    # Optional. The passages are sent to this address: another machine must be allowed on purpose.
    ollama: str = field(default_factory=lambda: _env("OLLAMA", "http://127.0.0.1:11434"))
    writing_model: str = field(default_factory=lambda: _env("WRITING_MODEL", "qwen3.5:4b"))
    remote_writing: bool = field(default_factory=lambda: _env("REMOTE_WRITING", "no") == "yes")

    @property
    def database(self) -> Path:
        return self.data_dir / "aplomb.sqlite3"

    @property
    def pdf_dir(self) -> Path:
        return self.data_dir / "pdf"

    @property
    def aside_dir(self) -> Path:
        """PDFs that the database does not know. Aplomb never deletes anything there."""
        return self.data_dir / "pdf-sans-bibliotheque"

    @property
    def model_dir(self) -> Path:
        return self.data_dir / "models"

    @property
    def import_dir(self) -> Path:
        return self.data_dir / "import"
