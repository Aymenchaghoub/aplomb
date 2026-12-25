"""A stand-in for arXiv: recorded answer formats, invented articles, no network."""

from __future__ import annotations

import threading
import time
from dataclasses import dataclass, field
from pathlib import Path
from xml.sax.saxutils import escape

import httpx
import pymupdf

FIXTURE_PDF = Path(__file__).parents[1] / "fixtures" / "pdf" / "fixture.pdf"


def stamped(stamp: str | None = None, source: Path = FIXTURE_PDF) -> bytes:
    """The project's test PDF, with the mark arXiv prints in the margin of the first page."""
    with pymupdf.open(source) as pdf:
        if stamp:
            pdf[0].insert_text((30, 560), f"arXiv:{stamp}  [cs.CL]  2 Aug 2023", rotate=90)
        return pdf.tobytes()


def scanned() -> bytes:
    """A page made of one image, without any text."""
    with pymupdf.open() as pdf:
        pdf.new_page().draw_rect((50, 50, 300, 300), fill=(0, 0, 0))
        return pdf.tobytes()


@dataclass
class Paper:
    arxiv_id: str = "2401.00001"
    versions: int = 1
    title: str = "Quillon: Gated Relays for Low-Cost Translation"
    authors: tuple[str, ...] = ("Ada Fictive", "Bruno Inventé")
    comment: str | None = "3 pages, invented results"
    pdf: bytes | None = field(default_factory=stamped)
    withdrawn: tuple[int, ...] = ()
    slow: float = 0  # seconds between the two halves of the PDF
    redirects_to: str | None = None  # the PDF address sends elsewhere
    listed: int | None = None  # versions known by the slower of the two services
    answers_as: str | None = None  # identifier returned instead of the requested one


class FakeArxiv(httpx.BaseTransport):
    """Answers like export.arxiv.org and oaipmh.arxiv.org, and records every request."""

    def __init__(self, *papers: Paper) -> None:
        self.papers = {paper.arxiv_id: paper for paper in papers}
        self.requests: list[tuple[float, str]] = []
        self.down = False
        self.busy = 0  # number of next requests answered with 503
        self.oai_down = False
        self.hold_pdf: threading.Event | None = None

    def handle_request(self, request: httpx.Request) -> httpx.Response:
        self.requests.append((time.monotonic(), str(request.url)))
        if self.down:
            raise httpx.ConnectError("no network", request=request)
        if self.busy:
            self.busy -= 1
            return httpx.Response(503)
        if request.url.host == "oaipmh.arxiv.org":
            return self._versions(request)
        if request.url.path == "/api/query":
            return self._record(request)
        return self._pdf(request)

    def _paper(self, reference: str) -> tuple[Paper | None, int]:
        arxiv_id, _, version = reference.partition("v")
        paper = self.papers.get(arxiv_id)
        number = int(version) if version else ((paper.listed or paper.versions) if paper else 0)
        return (paper if paper and number <= paper.versions else None), number

    def _record(self, request: httpx.Request) -> httpx.Response:
        paper, version = self._paper(request.url.params["id_list"])
        entry = ""
        if paper:
            authors = "".join(f"<author><name>{escape(a)}</name></author>" for a in paper.authors)
            comment = (
                f"<arxiv:comment>{escape(paper.comment)}</arxiv:comment>" if paper.comment else ""
            )
            entry = f"""<entry>
              <id>http://arxiv.org/abs/{paper.answers_as or f"{paper.arxiv_id}v{version}"}</id>
              <title>{escape(paper.title)}</title>
              <updated>2024-0{version}-02T10:00:00Z</updated>
              <published>2024-01-02T10:00:00Z</published>
              <summary>An invented abstract.</summary>{comment}{authors}
              <arxiv:primary_category term="cs.CL"/></entry>"""
        return httpx.Response(
            200,
            text=f"""<?xml version='1.0' encoding='UTF-8'?>
            <feed xmlns="http://www.w3.org/2005/Atom"
                  xmlns:arxiv="http://arxiv.org/schemas/atom">{entry}</feed>""",
        )

    def _versions(self, request: httpx.Request) -> httpx.Response:
        paper = self.papers.get(request.url.params["identifier"].removeprefix("oai:arXiv.org:"))
        if self.oai_down or paper is None:
            return httpx.Response(503)
        versions = "".join(
            f'<version version="v{n}"><date>Tue, 02 Jan 2024 10:00:00 GMT</date>'
            f"<size>{0 if n in paper.withdrawn else 90}kb</size>"
            f"<source_type>{'I' if n in paper.withdrawn else 'D'}</source_type></version>"
            for n in range(1, paper.versions + 1)
        )
        return httpx.Response(
            200,
            text=f"""<OAI-PMH xmlns="http://www.openarchives.org/OAI/2.0/"><GetRecord><record>
            <metadata><arXivRaw xmlns="http://arxiv.org/OAI/arXivRaw/">
            <id>{paper.arxiv_id}</id>{versions}</arXivRaw></metadata></record></GetRecord>
            </OAI-PMH>""",
        )

    def _pdf(self, request: httpx.Request) -> httpx.Response:
        paper, version = self._paper(request.url.path.removeprefix("/pdf/"))
        if paper is None or paper.pdf is None or version in paper.withdrawn:
            return httpx.Response(404)
        if paper.redirects_to and not request.url.path.endswith(paper.redirects_to):
            address = f"https://arxiv.org/pdf/{paper.redirects_to}"
            return httpx.Response(301, headers={"location": address})
        content = paper.pdf

        def body():
            yield content[: len(content) // 2]
            if self.hold_pdf:
                self.hold_pdf.wait(10)
            time.sleep(paper.slow)
            yield content[len(content) // 2 :]

        return httpx.Response(200, content=body(), headers={"content-length": str(len(content))})
