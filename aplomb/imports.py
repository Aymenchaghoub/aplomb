"""Import jobs. One at a time, visible step by step, and cancellable until the last one."""

from __future__ import annotations

import logging
import shutil
import threading
import uuid
from collections.abc import Callable
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from aplomb.arxiv import ArxivClient, Reference, check_same_article, parse_reference
from aplomb.config import Settings
from aplomb.errors import AplombError, Cancelled, NotFoundError
from aplomb.library import Library
from aplomb.pdf.reading import read_in_child

log = logging.getLogger("aplomb.imports")
KEPT_JOBS = 50
FINAL = {"done", "failed", "cancelled"}


@dataclass
class Job:
    wanted: Reference
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    # waiting, identity, download, reading, saving, done, failed, cancelled
    state: str = "waiting"
    title: str | None = None
    version: int | None = None
    done: int = 0
    total: int | None = None
    article_id: int | None = None
    already_present: bool = False
    error: dict | None = None
    cancelled: threading.Event = field(default_factory=threading.Event)

    def as_dict(self) -> dict:
        return {
            "id": self.id,
            "reference": str(self.wanted),
            "state": self.state,
            "title": self.title,
            "version": self.version,
            "done": self.done,
            "total": self.total,
            "article_id": self.article_id,
            "already_present": self.already_present,
            "error": self.error,
        }


class Importer:
    def __init__(
        self,
        settings: Settings,
        library: Library,
        arxiv: ArxivClient,
        on_saved: Callable[[int], None] = lambda article_id: None,
    ) -> None:
        self._on_saved = on_saved
        self._settings = settings
        self._library = library
        self._arxiv = arxiv
        self._jobs: dict[str, Job] = {}
        self._guard = threading.Lock()
        self._worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="import")

    def close(self) -> None:
        with self._guard:
            jobs = list(self._jobs.values())
        for job in jobs:
            job.cancelled.set()
        self._worker.shutdown(wait=True, cancel_futures=True)

    def start(self, text: str) -> dict:
        job = Job(parse_reference(text))
        if present := self._library.find(job.wanted):
            self._found(job, present["id"], already_present=True)
            job.state = "done"
        with self._guard:
            finished = [other for other in self._jobs.values() if other.state in FINAL]
            for old in finished[: max(0, len(self._jobs) - KEPT_JOBS + 1)]:
                del self._jobs[old.id]
            if len(self._jobs) >= KEPT_JOBS:
                raise AplombError("too_many_imports", "Trop d’imports sont déjà en attente.")
            self._jobs[job.id] = job
        if job.state != "done":
            self._worker.submit(self._run, job)
        return job.as_dict()

    def _job(self, job_id: str) -> Job:
        with self._guard:
            job = self._jobs.get(job_id)
        if job is None:
            raise NotFoundError(
                "no_import",
                "Cet import n’existe plus, sans doute parce qu’Aplomb a redémarré. Relance-le.",
            )
        return job

    def status(self, job_id: str) -> dict:
        return self._job(job_id).as_dict()

    def cancel(self, job_id: str) -> dict:
        """Ask for the end of the import. Once the article is being saved, it is too late."""
        job = self._job(job_id)
        with self._guard:
            if job.state not in {"saving", *FINAL}:
                job.cancelled.set()
            if job.state == "waiting":
                job.state = "cancelled"
        return job.as_dict()

    def _found(self, job: Job, article_id: int, already_present: bool) -> None:
        job.article_id = article_id
        job.already_present = already_present
        article = self._library.article(article_id)
        job.title, job.version = article["title"], article["version"]

    def _run(self, job: Job) -> None:
        file = self._settings.import_dir / f"{job.id}.pdf"
        try:
            self._import(job, file)
            end = "done"
        except Cancelled:
            end = "cancelled"
        except AplombError as error:
            job.error = error.as_dict()
            end = "failed"
        except Exception:
            log.exception("import failed")
            job.error = {
                "code": "internal",
                "message": "L’import s’est arrêté à cause d’une erreur d’Aplomb. "
                "Rien n’a été enregistré.",
            }
            end = "failed"
        try:
            file.unlink(missing_ok=True)
        finally:
            job.state = end  # told last: nothing is left behind once the reader sees it

    def _import(self, job: Job, file) -> None:
        def step(state: str) -> None:
            with self._guard:
                if job.cancelled.is_set():
                    raise Cancelled
                job.done, job.total = 0, None
                job.state = state

        def progress(done: int, total: int | None) -> None:
            job.done, job.total = done, total

        step("identity")
        record = self._arxiv.fetch_record(job.wanted, job.cancelled)
        versions = self._arxiv.fetch_versions(record.arxiv_id, job.cancelled)
        latest = max((version.number for version in versions or []), default=record.version)
        if job.wanted.version is None and latest > record.version:
            # The two arXiv services are not updated at the same time.
            newer = Reference(record.arxiv_id, latest)
            record = self._arxiv.fetch_record(newer, job.cancelled)
        exact = Reference(record.arxiv_id, record.version)
        job.title, job.version = record.title, record.version
        if present := self._library.find(exact):
            self._found(job, present["id"], already_present=True)
            return

        step("download")
        limit = self._settings.max_pdf_bytes
        if aside := self._library.find_set_aside(exact):
            shutil.copyfile(aside, file)  # the original stays there until the article is saved
        elif not self._arxiv.fetch_pdf(exact, file, limit, job.cancelled, progress):
            withdrawn = any(v.number == record.version and v.withdrawn for v in versions or [])
            others = [v.number for v in versions or [] if not v.withdrawn]
            raise AplombError(
                "withdrawn" if withdrawn else "no_pdf",
                (
                    f"La version {record.version} a été retirée : arXiv n’en propose plus le PDF."
                    if withdrawn
                    else f"arXiv ne propose pas de PDF pour la version {record.version}."
                )
                + " Rien n’a été enregistré.",
                comment=record.comment,
                arxiv_id=record.arxiv_id,
                other_versions=others,
            )

        step("reading")
        reading = read_in_child(
            file,
            self._settings.max_pages,
            self._settings.reading_timeout,
            self._settings.reading_memory,
            job.cancelled,
            progress,
        )
        if reading.stamp:
            printed_id, _, printed_version = reading.stamp.rpartition("v")
            check_same_article(exact, Reference(printed_id, int(printed_version)))

        step("saving")
        article_id, is_new = self._library.add(record, versions, file, reading)
        self._found(job, article_id, already_present=not is_new)
        self._on_saved(article_id)
