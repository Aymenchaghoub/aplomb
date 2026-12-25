"""Read arXiv: identifiers, metadata, versions and PDF files.

Two sources are used, one request at a time: the Atom API for the requested version, and the
arXivRaw format of the OAI-PMH interface for the list of versions.
"""

from __future__ import annotations

import logging
import re
import threading
import time
from collections.abc import Callable
from dataclasses import asdict, dataclass
from datetime import UTC, datetime
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.parse import urljoin, urlsplit

import httpx
from defusedxml import DefusedXmlException, ElementTree

from aplomb.errors import AplombError, Cancelled

log = logging.getLogger(__name__)

API_URL = "https://export.arxiv.org/api/query"
OAI_URL = "https://oaipmh.arxiv.org/oai"
PDF_URL = "https://export.arxiv.org/pdf"
HOSTS = {"arxiv.org", "www.arxiv.org", "export.arxiv.org", "oaipmh.arxiv.org"}
USER_AGENT = "Aplomb/1.0 (local reading app)"
MAX_PAUSE = 60  # seconds, even if arXiv asks for more
MAX_METADATA_BYTES = 5 * 1024 * 1024

_NEW_ID = r"\d{4}\.\d{4,5}"
_OLD_ID = r"[a-z][a-z-]*(?:\.[A-Za-z]{2})?/\d{7}"
_REFERENCE = re.compile(rf"(?P<id>{_NEW_ID}|{_OLD_ID})(?:v(?P<version>[1-9]\d{{0,3}}))?")
_ATOM = {"a": "http://www.w3.org/2005/Atom", "x": "http://arxiv.org/schemas/atom"}
_RAW = {"r": "http://arxiv.org/OAI/arXivRaw/"}


@dataclass(frozen=True)
class Reference:
    """What the reader asked for. Without a version, the latest one is wanted."""

    arxiv_id: str
    version: int | None = None

    def __str__(self) -> str:
        return self.arxiv_id + (f"v{self.version}" if self.version else "")


@dataclass(frozen=True)
class Version:
    number: int
    date: str
    withdrawn: bool


@dataclass(frozen=True)
class Record:
    """One version of an article, as described by arXiv."""

    arxiv_id: str
    version: int
    title: str
    authors: list[str]
    abstract: str
    comment: str | None
    first_date: str
    version_date: str
    category: str | None

    def as_dict(self) -> dict:
        return asdict(self)


def parse_reference(text: str) -> Reference:
    """Accept an identifier, `arXiv:…`, or an arxiv.org link. Refuse anything else."""
    text = text.strip()
    if "://" in text or re.match(r"(?:www\.|export\.)?arxiv\.org/", text, re.I):
        try:
            url = urlsplit(text if "://" in text else f"https://{text}")
            is_arxiv = url.scheme in {"http", "https"} and url.hostname in HOSTS
        except ValueError:
            is_arxiv = False
        path = is_arxiv and re.fullmatch(r"/(?:abs|pdf|html)/(.+?)(?:\.pdf)?/?", url.path)
        if not path:
            raise AplombError(
                "invalid_reference",
                "Ce lien ne mène pas à un article arXiv. "
                "Colle un lien comme https://arxiv.org/abs/1706.03762.",
            )
        text = path[1]
    text = re.sub(r"^arxiv:\s*", "", text, flags=re.I)
    match = _REFERENCE.fullmatch(text)
    if not match:
        raise AplombError(
            "invalid_reference",
            "Identifiant arXiv non reconnu. Exemples : 1706.03762, 1706.03762v7 ou hep-th/9901001.",
        )
    return Reference(match["id"], int(match["version"]) if match["version"] else None)


def _unreachable() -> AplombError:
    return AplombError(
        "arxiv_unreachable",
        "arXiv ne répond pas. Rien n’a été enregistré. Vérifie ta connexion, puis réessaie "
        "dans quelques minutes. Tes articles déjà importés restent lisibles.",
    )


class ArxivClient:
    """One request at a time, with the delay arXiv asks for, and only to arXiv hosts."""

    def __init__(
        self, delay: float, timeout: float, transport: httpx.BaseTransport | None = None
    ) -> None:
        self._http = httpx.Client(
            # Without compression, the size limit holds for what is really received.
            headers={"User-Agent": USER_AGENT, "Accept-Encoding": "identity"},
            timeout=timeout,
            transport=transport,
            follow_redirects=False,
        )
        self._delay = delay
        self._total_timeout = 10 * timeout
        self._turn = threading.Lock()
        self._last = -delay

    def close(self) -> None:
        self._http.close()

    def _download(
        self,
        url: str,
        params: dict[str, str] | None,
        limit: int,
        write: Callable[[bytes], object],
        cancelled: threading.Event,
        progress: Callable[[int, int | None], None] | None = None,
        wanted: Reference | None = None,
    ) -> int:
        """Send the body to `write` and return the HTTP status.

        Redirects stay on arXiv. For a PDF, they must lead to the `wanted` version.
        """
        deadline = time.monotonic() + self._total_timeout
        # arXiv is sometimes busy for a few seconds. Two more tries, each time further apart.
        pauses = [2 * self._delay, 5 * self._delay]
        with self._turn:
            for _ in range(8):
                if cancelled.wait(max(0.0, self._last + self._delay - time.monotonic())):
                    raise Cancelled
                pause = None
                try:
                    with self._http.stream("GET", url, params=params) as response:
                        if response.is_redirect:
                            target = urljoin(str(response.url), response.headers["location"])
                            parts = urlsplit(target)
                            if parts.scheme != "https" or parts.hostname not in HOSTS:
                                raise AplombError(
                                    "arxiv_unexpected",
                                    "arXiv a renvoyé vers un autre site. Rien n’a été enregistré.",
                                )
                            if wanted:
                                check_same_article(wanted, parse_reference(target))
                            url, params = target, None
                            continue
                        if response.status_code == 429 or response.status_code >= 500:
                            log.warning("arXiv answered %s", response.status_code)
                            if not pauses:
                                raise _unreachable()
                            asked = response.headers.get("retry-after", "")
                            pause = pauses.pop(0)
                            if asked.isdigit():
                                pause = min(max(pause, int(asked)), MAX_PAUSE)
                            continue
                        if response.status_code != 200:
                            return response.status_code
                        if response.headers.get("content-encoding", "identity") != "identity":
                            raise _unreachable()
                        total = response.headers.get("content-length", "")
                        expected = int(total) if total.isdigit() else None
                        size = 0
                        # Fragments as they come: a slow answer can still be cancelled.
                        for chunk in response.iter_bytes():
                            if cancelled.is_set():
                                raise Cancelled
                            if time.monotonic() > deadline:
                                raise _unreachable()
                            size += len(chunk)
                            if size > limit:
                                raise AplombError(
                                    "too_large",
                                    "Ce fichier dépasse la taille acceptée par Aplomb "
                                    f"({limit // (1024 * 1024)} Mo). Rien n’a été enregistré.",
                                )
                            write(chunk)
                            if progress:
                                progress(size, expected)
                        return 200
                except httpx.HTTPError as error:
                    log.warning("arXiv request failed: %s", type(error).__name__)
                    raise _unreachable() from error
                finally:
                    self._last = time.monotonic() + (pause or 0)
        raise _unreachable()

    def _xml(self, url: str, params: dict[str, str], cancelled: threading.Event):
        body = bytearray()
        status = self._download(url, params, MAX_METADATA_BYTES, body.extend, cancelled)
        if status != 200:
            raise _unreachable()
        try:
            return ElementTree.fromstring(bytes(body))
        except (ElementTree.ParseError, DefusedXmlException) as error:
            raise AplombError(
                "arxiv_unexpected",
                "La réponse d’arXiv est illisible. Rien n’a été enregistré. Réessaie plus tard.",
            ) from error

    def fetch_record(self, wanted: Reference, cancelled: threading.Event) -> Record:
        """Metadata of the requested version. The answer must be about that very article."""
        feed = self._xml(API_URL, {"id_list": str(wanted), "max_results": "1"}, cancelled)
        entry = feed.find("a:entry", _ATOM)
        if entry is None:
            raise AplombError(
                "not_found",
                f"arXiv ne connaît pas {wanted}. Rien n’a été enregistré. Vérifie l’identifiant"
                + (" et le numéro de version." if wanted.version else "."),
            )

        def text(path: str) -> str:
            return " ".join((entry.findtext(path, "", _ATOM) or "").split())

        link = urlsplit(text("a:id")).path.removeprefix("/abs/")
        found = _REFERENCE.fullmatch(link)
        if not found or not found["version"]:
            raise AplombError(
                "arxiv_unexpected",
                "La réponse d’arXiv ne permet pas d’identifier l’article. Rien n’a été enregistré.",
            )
        got = Reference(found["id"], int(found["version"]))
        check_same_article(wanted, got)
        category = entry.find("x:primary_category", _ATOM)
        return Record(
            arxiv_id=got.arxiv_id,
            version=got.version or 1,
            title=text("a:title") or str(got),
            authors=[
                " ".join((name.text or "").split())
                for name in entry.findall("a:author/a:name", _ATOM)
            ],
            abstract=text("a:summary"),
            comment=text("x:comment") or None,
            first_date=text("a:published"),
            version_date=text("a:updated"),
            category=category.get("term") if category is not None else None,
        )

    def fetch_versions(self, arxiv_id: str, cancelled: threading.Event) -> list[Version] | None:
        """Every version with its date, or None if arXiv did not say."""
        try:
            root = self._xml(
                OAI_URL,
                {
                    "verb": "GetRecord",
                    "identifier": f"oai:arXiv.org:{arxiv_id}",
                    "metadataPrefix": "arXivRaw",
                },
                cancelled,
            )
        except AplombError:
            return None
        raw = root.find(".//r:arXivRaw", _RAW)
        if raw is None or raw.findtext("r:id", "", _RAW).strip() != arxiv_id:
            return None
        versions = []
        try:
            for item in raw.findall("r:version", _RAW):
                # A withdrawn version has no source: arXiv reports type I and zero kilobyte.
                kinds = (item.findtext("r:source_type", "", _RAW) or "").strip()
                date = parsedate_to_datetime(item.findtext("r:date", "", _RAW))
                versions.append(
                    Version(
                        int(item.get("version", "").removeprefix("v")),
                        date.astimezone(UTC).isoformat().replace("+00:00", "Z"),
                        "I" in kinds,
                    )
                )
        except (TypeError, ValueError):
            return None
        return versions or None

    def fetch_pdf(
        self,
        wanted: Reference,
        target: Path,
        limit: int,
        cancelled: threading.Event,
        progress: Callable[[int, int | None], None],
    ) -> bool:
        """Download the PDF of one exact version. False if arXiv has none."""
        with target.open("wb") as file:
            status = self._download(
                f"{PDF_URL}/{wanted}", None, limit, file.write, cancelled, progress, wanted
            )
        if status != 200:
            return False
        with target.open("rb") as file:
            if b"%PDF-" not in file.read(1024):
                raise AplombError(
                    "arxiv_unexpected",
                    "arXiv n’a pas renvoyé un PDF. Rien n’a été enregistré. Réessaie plus tard.",
                )
        return True


def check_same_article(wanted: Reference, got: Reference) -> None:
    if got.arxiv_id != wanted.arxiv_id or (wanted.version and got.version != wanted.version):
        raise AplombError(
            "wrong_article",
            f"Tu as demandé {wanted}, mais arXiv a renvoyé {got}. "
            "L’import est refusé et rien n’a été enregistré.",
            wanted=str(wanted),
            received=str(got),
        )


def now() -> str:
    return datetime.now(UTC).isoformat(timespec="seconds").replace("+00:00", "Z")
