"""Writing jobs: one answer at a time, from the passages on screen, and cancellable at any time."""

from __future__ import annotations

import logging
import threading
import uuid
from concurrent.futures import ThreadPoolExecutor
from dataclasses import dataclass, field

from aplomb.answer import INSTRUCTIONS, InvalidOutputError, assemble, parse, prompt, shape
from aplomb.errors import AplombError, Cancelled, NotFoundError
from aplomb.library import Library
from aplomb.ollama import Ollama, WriterError
from aplomb.search import SHOWN

log = logging.getLogger(__name__)
KEPT_JOBS = 20
FINAL = {"done", "failed", "cancelled"}
SWITCH = "writing"


@dataclass
class Job:
    article_id: int
    question: str
    passage_ids: list[int]
    id: str = field(default_factory=lambda: uuid.uuid4().hex)
    # waiting, reading (the model reads the passages), writing, done, failed, cancelled
    state: str = "waiting"
    answer: dict | None = None
    error: dict | None = None
    cancelled: threading.Event = field(default_factory=threading.Event)

    def as_dict(self) -> dict:
        return {"id": self.id, "state": self.state, "answer": self.answer, "error": self.error}


class Writing:
    def __init__(self, library: Library, writer: Ollama) -> None:
        self._library = library
        self._writer = writer
        self._jobs: dict[str, Job] = {}
        self._guard = threading.Lock()
        self._worker = ThreadPoolExecutor(max_workers=1, thread_name_prefix="writing")
        library.forget_old_traces()

    def close(self) -> None:
        with self._guard:
            jobs = list(self._jobs.values())
        for job in jobs:
            job.cancelled.set()
        self._worker.shutdown(wait=True, cancel_futures=True)
        self._writer.close()

    def status(self) -> dict:
        """The pilot does not justify it by default: the reader turns it on, knowing its limits."""
        return {
            "state": self._writer.state(),  # refused, absent, no_model or ready
            "model": self._writer.model,
            "enabled": self._library.setting(SWITCH) == "on",
            "is_local": self._writer.is_local,
        }

    def switch(self, enabled: bool) -> dict:
        self._library.set_setting(SWITCH, "on" if enabled else "off")
        return self.status()

    def start(self, article_id: int, question: str, passage_ids: list[int]) -> dict:
        if self._library.setting(SWITCH) != "on":
            raise AplombError("writing_off", "La rédaction est désactivée.")
        question = " ".join(question.split())
        self._given(article_id, passage_ids)
        self._library.keep_question(article_id, question)
        job = Job(article_id, question, passage_ids)
        with self._guard:
            finished = [other for other in self._jobs.values() if other.state in FINAL]
            for old in finished[: max(0, len(self._jobs) - KEPT_JOBS + 1)]:
                del self._jobs[old.id]
            if len(self._jobs) >= KEPT_JOBS:
                raise AplombError("too_many_answers", "Trop de réponses sont déjà en attente.")
            self._jobs[job.id] = job
        self._worker.submit(self._run, job)
        return job.as_dict()

    def _given(self, article_id: int, passage_ids: list[int]) -> list[dict]:
        """The passages on screen, checked: an answer never uses another article."""
        known = {passage["id"]: passage for passage in self._library.passages(article_id)}
        if not 1 <= len(passage_ids) <= SHOWN or any(i not in known for i in passage_ids):
            raise AplombError("no_passage", "Ces passages ne sont plus dans cet article.")
        return [known[i] for i in passage_ids]

    def _job(self, job_id: str) -> Job:
        with self._guard:
            job = self._jobs.get(job_id)
        if job is None:
            raise NotFoundError(
                "no_answer",
                "Cette rédaction n’existe plus, sans doute parce qu’Aplomb a redémarré.",
            )
        return job

    def job(self, job_id: str) -> dict:
        return self._job(job_id).as_dict()

    def cancel(self, job_id: str) -> dict:
        job = self._job(job_id)
        with self._guard:
            job.cancelled.set()
            if job.state == "waiting":
                job.state = "cancelled"
        return job.as_dict()

    def forget(self, article_id: int, question: str | None = None) -> None:
        """What was deleted leaves the memory too. Without a question: everything of the article."""
        with self._guard:
            for job in list(self._jobs.values()):
                if job.article_id == article_id and question in {None, job.question}:
                    job.cancelled.set()
                    del self._jobs[job.id]

    def _run(self, job: Job) -> None:
        trace: dict = {"model": self._writer.model, "question": job.question}
        try:
            self._write(job, trace)
        except Cancelled:
            job.state = "cancelled"
            return
        except WriterError as error:
            trace["failure"] = error.reason
            job.error = error.as_dict()
            job.state = "failed"
        except InvalidOutputError as error:
            trace["failure"] = str(error)
            job.error = WriterError(str(error), answered=True).as_dict()
            job.state = "failed"
        except AplombError as error:  # the article or the question was deleted meanwhile
            job.error = error.as_dict()
            job.state = "failed"
            return
        except Exception:
            log.exception("writing failed")
            trace["failure"] = "erreur d’Aplomb"
            job.error = WriterError("", answered=True).as_dict()
            job.state = "failed"
        try:
            self._library.save_trace(job.article_id, trace)
        except AplombError:
            pass  # deleted meanwhile: its traces go with it

    def _write(self, job: Job, trace: dict) -> None:
        if job.cancelled.is_set():
            raise Cancelled
        job.state = "reading"
        article = self._library.article(job.article_id)
        given = self._given(job.article_id, job.passage_ids)

        def progress(pieces: int) -> None:
            job.state = "writing"

        text, cost = self._writer.write(
            INSTRUCTIONS,
            prompt(job.question, article["title"], given),
            shape(len(given)),
            job.cancelled,
            progress,
        )
        trace |= {"output": text, "cost": cost}
        claims, abstention, part = parse(text, cost)
        everything = self._library.passages(job.article_id)
        answer, trace["claims"] = assemble(
            job.question, claims, abstention, part, given, everything
        )
        if job.cancelled.is_set():
            raise Cancelled
        self._library.save_answer(job.article_id, job.question, self._writer.model, answer)
        job.answer = self._library.answer(job.article_id, job.question)
        job.state = "done"
