"""Read a PDF in a child process.

A PDF comes from the network and is parsed by native code. The child process can crash, hang or be
cancelled without taking the application down, and it never opens a network connection.
"""

from __future__ import annotations

import json
import queue
import re
import resource
import subprocess
import sys
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from pathlib import Path

import pymupdf

from aplomb.errors import AplombError, Cancelled
from aplomb.pdf.passages import read_passages

# Fewer readable characters than this per page on average: the PDF is made of images.
MIN_CHARS_PER_PAGE = 100
# arXiv prints « arXiv:1706.03762v7  [cs.CL]  2 Aug 2023 » in the margin of the first page.
STAMP = re.compile(
    r"arXiv:(?P<id>\S+?)v(?P<version>\d+)\s+\[[\w.-]+\]\s+\d{1,2}\s+[A-Z][a-z]{2}\s+\d{4}"
)


@dataclass
class Reading:
    page_count: int
    stamp: str | None  # identifier printed by arXiv in the margin, if there is one
    passages: list[dict]


def _refuse(code: str, message: str) -> AplombError:
    return AplombError(code, message + " Rien n’a été enregistré.")


def read(path: Path, max_pages: int, progress: Callable[[int, int], None]) -> Reading:
    """Read the whole PDF. Only called in the child process, or directly by the tests."""
    # The default boxes are taller than the line pitch and would cover the next lines (ADR 0001).
    pymupdf.TOOLS.set_small_glyph_heights(True)
    pymupdf.TOOLS.mupdf_display_errors(False)
    try:
        pdf = pymupdf.open(path, filetype="pdf")
    except (pymupdf.FileDataError, pymupdf.EmptyFileError, RuntimeError) as error:
        raise _refuse("unreadable_pdf", "Ce PDF est illisible ou abîmé.") from error
    with pdf:
        if pdf.needs_pass:
            raise _refuse("unreadable_pdf", "Ce PDF est protégé par un mot de passe.")
        if pdf.page_count == 0:
            raise _refuse("unreadable_pdf", "Ce PDF ne contient aucune page.")
        if pdf.page_count > max_pages:
            raise _refuse(
                "too_long",
                f"Ce PDF a {pdf.page_count} pages. Aplomb en accepte {max_pages} au plus.",
            )
        chars = 0
        for page in pdf:
            chars += sum(char.isalnum() for char in page.get_text("text"))
        if chars < MIN_CHARS_PER_PAGE * pdf.page_count:
            raise _refuse(
                "no_text",
                "Ce PDF ne contient pas de texte lisible : ses pages sont sans doute des images. "
                "Aplomb ne peut pas y chercher de passage.",
            )
        passages = [passage.as_dict() for passage in read_passages(pdf, progress)]
        return Reading(page_count=pdf.page_count, stamp=_stamp(pdf), passages=passages)


def _stamp(pdf: pymupdf.Document) -> str | None:
    match = STAMP.search(" ".join(pdf[0].get_text("text").split()))
    return f"{match['id']}v{match['version']}" if match else None


def _child(path: str, max_pages: int, memory: int) -> None:
    """One JSON object per line on the standard output: progress, then the result."""
    # The parser of a hostile PDF may ask for any amount of memory.
    resource.setrlimit(resource.RLIMIT_AS, (memory, memory))

    def send(**message) -> None:
        print(json.dumps(message), flush=True)

    if max_pages == 0:  # only the stamp
        pymupdf.TOOLS.mupdf_display_errors(False)
        with pymupdf.open(path, filetype="pdf") as pdf:
            return send(stamp=_stamp(pdf))
    try:
        reading = read(Path(path), max_pages, lambda page, count: send(page=page, count=count))
        send(result=asdict(reading))
    except AplombError as error:
        send(refused=[error.code, error.message])


def _command(path: Path, max_pages: int, memory: int) -> dict:
    command = [sys.executable, "-m", "aplomb.pdf.reading", str(path.resolve())]
    return {
        "args": [*command, str(max_pages), str(memory)],
        "stdin": subprocess.DEVNULL,
        "stdout": subprocess.PIPE,
        "stderr": subprocess.DEVNULL,
        "cwd": Path(__file__).parents[2],
        "env": {"PYTHONPATH": str(Path(__file__).parents[2]), "PYTHONUTF8": "1"},
    }


def stamp_in_child(path: Path, memory: int, timeout: float = 20) -> str | None:
    """The identifier printed by arXiv on the first page, if this PDF can be read."""
    try:
        done = subprocess.run(**_command(path, 0, memory), timeout=timeout, check=True)
        return json.loads(done.stdout)["stamp"]
    except (subprocess.SubprocessError, ValueError):
        return None


def read_in_child(
    path: Path,
    max_pages: int,
    timeout: float,
    memory: int,
    cancelled: threading.Event,
    progress: Callable[[int, int], None],
) -> Reading:
    """Read the PDF in another process, killed on timeout and on cancellation."""
    process = subprocess.Popen(**_command(path, max_pages, memory))
    lines: queue.SimpleQueue[bytes | None] = queue.SimpleQueue()

    def listen() -> None:
        for line in process.stdout:
            lines.put(line)
        lines.put(None)

    listener = threading.Thread(target=listen, daemon=True)
    listener.start()
    deadline = time.monotonic() + timeout
    try:
        while True:
            if cancelled.is_set():
                raise Cancelled
            if time.monotonic() > deadline:
                raise _refuse("reading_too_long", "La lecture de ce PDF prend trop de temps.")
            try:
                line = lines.get(timeout=0.1)
            except queue.Empty:
                continue
            if line is None:
                raise _refuse("unreadable_pdf", "La lecture de ce PDF a échoué.")
            message = json.loads(line)
            if "result" in message:
                return Reading(**message["result"])
            if "refused" in message:
                raise AplombError(*message["refused"])
            progress(message["page"], message["count"])
    finally:
        process.kill()
        process.wait()
        listener.join()
        process.stdout.close()


if __name__ == "__main__":
    _child(sys.argv[1], int(sys.argv[2]), int(sys.argv[3]))
