"""The application under test: real database, real files, a fake arXiv and nothing else."""

from __future__ import annotations

import time
from collections.abc import Iterator
from contextlib import contextmanager
from pathlib import Path

from fastapi.testclient import TestClient

from aplomb.api import create_app
from aplomb.config import Settings
from tests.support.fake_arxiv import FakeArxiv

FINAL = {"done", "failed", "cancelled"}


class App:
    def __init__(self, client: TestClient, settings: Settings) -> None:
        self.http = client
        self.settings = settings

    def start(self, reference: str) -> dict:
        answer = self.http.post("/api/imports", json={"reference": reference})
        assert answer.status_code == 202, answer.text
        return answer.json()

    def wait(self, job_id: str, states: set[str] = FINAL) -> dict:
        deadline = time.monotonic() + 30
        while time.monotonic() < deadline:
            job = self.http.get(f"/api/imports/{job_id}").json()
            if job["state"] in states | FINAL:
                return job
            time.sleep(0.02)
        raise AssertionError(f"the import is still {job['state']}")

    def run(self, reference: str) -> dict:
        return self.wait(self.start(reference)["id"])

    def articles(self) -> list[dict]:
        return self.http.get("/api/articles").json()

    def files(self) -> list[Path]:
        return [
            path
            for folder in (self.settings.pdf_dir, self.settings.import_dir)
            for path in folder.iterdir()
        ]


@contextmanager
def running(settings: Settings, arxiv: FakeArxiv) -> Iterator[App]:
    with TestClient(create_app(settings, arxiv), base_url="http://127.0.0.1:8400") as client:
        yield App(client, settings)
