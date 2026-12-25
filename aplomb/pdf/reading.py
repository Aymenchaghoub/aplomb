"""Read a PDF in a child process.

A PDF comes from the network and is parsed by native code. The child process can crash, hang or be
cancelled without taking the application down, and it never opens a network connection.
"""

from __future__ import annotations

import multiprocessing
import re
import threading
import time
from collections.abc import Callable
from dataclasses import dataclass
from pathlib import Path

import pymupdf

from aplomb.arxiv import Cancelled
from aplomb.errors import AplombError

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
        stamp = None
        for number, page in enumerate(pdf, 1):
            text = page.get_text("text")
            chars += sum(char.isalnum() for char in text)
            if number == 1 and (match := STAMP.search(" ".join(text.split()))):
                stamp = f"{match['id']}v{match['version']}"
            progress(number, pdf.page_count)
        if chars < MIN_CHARS_PER_PAGE * pdf.page_count:
            raise _refuse(
                "no_text",
                "Ce PDF ne contient pas de texte lisible : ses pages sont sans doute des images. "
                "Aplomb ne peut pas y chercher de passage.",
            )
        return Reading(page_count=pdf.page_count, stamp=stamp)


def _child(path: str, max_pages: int, pipe) -> None:
    try:
        result = read(Path(path), max_pages, lambda page, count: pipe.send(("page", page, count)))
        pipe.send(("done", result))
    except AplombError as error:
        pipe.send(("refused", error.code, error.message))


def read_in_child(
    path: Path,
    max_pages: int,
    timeout: float,
    cancelled: threading.Event,
    progress: Callable[[int, int], None],
) -> Reading:
    context = multiprocessing.get_context("spawn")
    receiver, sender = context.Pipe(duplex=False)
    process = context.Process(target=_child, args=(str(path), max_pages, sender), daemon=True)
    process.start()
    sender.close()
    deadline = time.monotonic() + timeout
    try:
        while True:
            if cancelled.is_set():
                raise Cancelled
            if time.monotonic() > deadline:
                raise _refuse("reading_too_long", "La lecture de ce PDF prend trop de temps.")
            if not receiver.poll(0.1):
                continue
            try:
                message = receiver.recv()
            except EOFError as error:
                raise _refuse("unreadable_pdf", "La lecture de ce PDF a échoué.") from error
            if message[0] == "page":
                progress(message[1], message[2])
            elif message[0] == "refused":
                raise AplombError(message[1], message[2])
            else:
                return message[1]
    finally:
        process.kill()
        process.join()
        receiver.close()
