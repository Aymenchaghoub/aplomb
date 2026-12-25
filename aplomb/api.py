"""HTTP API and web interface, served from one local address."""

from __future__ import annotations

import threading
from collections.abc import AsyncIterator
from contextlib import asynccontextmanager
from typing import Annotated

import httpx
from fastapi import APIRouter, FastAPI, Request
from fastapi import Path as PathParam
from fastapi.exceptions import RequestValidationError
from fastapi.responses import FileResponse, JSONResponse, Response
from pydantic import BaseModel, Field
from starlette.exceptions import HTTPException

from aplomb import __version__
from aplomb.arxiv import ArxivClient, Reference
from aplomb.config import Settings
from aplomb.encoder import E5_SMALL, Model, ModelStore
from aplomb.errors import AplombError, Cancelled, UnavailableError
from aplomb.imports import Importer
from aplomb.library import Library
from aplomb.marks import marks
from aplomb.ollama import Ollama
from aplomb.outline import outline
from aplomb.search import SHOWN, Searcher
from aplomb.where import places
from aplomb.writing import Writing

LOCAL_NAMES = {"127.0.0.1", "localhost", "[::1]"}
# The interface loads nothing from the network. PDF.js needs a worker and blob images.
CONTENT_SECURITY_POLICY = "; ".join(
    [
        "default-src 'self'",
        "script-src 'self' 'wasm-unsafe-eval'",
        "worker-src 'self' blob:",
        "style-src 'self' 'unsafe-inline'",
        "img-src 'self' data: blob:",
        "font-src 'self' data: blob:",
        "connect-src 'self'",
        "object-src 'none'",
        "base-uri 'none'",
        "form-action 'none'",
        "frame-ancestors 'none'",
    ]
)


class ImportRequest(BaseModel):
    reference: str = Field(max_length=300)


class SearchRequest(BaseModel):
    question: str = Field(max_length=2000, pattern=r"\S")


class AnswerRequest(SearchRequest):
    passage_ids: list[int] = Field(min_length=1, max_length=SHOWN)


class WritingRequest(BaseModel):
    enabled: bool


class NumberRequest(BaseModel):
    number: str = Field(max_length=60)


class PageRequest(BaseModel):
    page: int = Field(ge=1)


def create_app(
    settings: Settings | None = None,
    arxiv_transport: httpx.BaseTransport | None = None,
    model: Model = E5_SMALL,
    model_transport: httpx.BaseTransport | None = None,
    writer_transport: httpx.BaseTransport | None = None,
) -> FastAPI:
    settings = settings or Settings()

    @asynccontextmanager
    async def lifespan(app: FastAPI) -> AsyncIterator[None]:
        library = Library(settings)
        arxiv = ArxivClient(settings.arxiv_delay, settings.arxiv_timeout, arxiv_transport)
        store = ModelStore(
            settings.model_dir, model, model_transport, on_ready=lambda: searcher.prepare()
        )
        searcher = Searcher(library, store)
        importer = Importer(settings, library, arxiv, on_saved=searcher.prepare)
        app.state.store, app.state.searcher = store, searcher
        writer = Ollama(
            settings.ollama, settings.writing_model, settings.remote_writing, writer_transport
        )
        app.state.writing = Writing(library, writer)
        searcher.prepare()
        app.state.library, app.state.importer, app.state.arxiv = library, importer, arxiv
        app.state.stopping = threading.Event()
        yield
        app.state.stopping.set()
        importer.close()
        app.state.writing.close()
        store.close()
        searcher.close()
        arxiv.close()
        library.close()

    app = FastAPI(
        title="Aplomb", version=__version__, lifespan=lifespan, docs_url=None, redoc_url=None
    )
    app.include_router(router, prefix="/api")

    @app.middleware("http")
    async def protect(request: Request, call_next) -> Response:
        """Only this machine and this page may talk to Aplomb.

        Checking the Host header stops a web page whose domain name was pointed at 127.0.0.1.
        Checking the Origin header stops any other site open in the same browser.
        """
        host = request.headers.get("host", "")
        name = host if host.endswith("]") else host.rsplit(":", 1)[0]
        origin = request.headers.get("origin")
        if name not in LOCAL_NAMES or (
            request.url.path.startswith("/api/")
            and (
                origin not in {None, f"http://{host}"}
                or request.headers.get("sec-fetch-site") in {"cross-site", "same-site"}
            )
        ):
            return JSONResponse(
                {"code": "forbidden", "message": "Aplomb répond seulement à sa propre page."}, 403
            )
        known = request.headers.get("x-aplomb-library")
        if known not in {None, app.state.library.name}:
            return JSONResponse(
                {
                    "code": "other_library",
                    "message": "Cette page vient d’une autre bibliothèque. Recharge-la.",
                },
                409,
            )
        response = await call_next(request)
        response.headers["X-Aplomb-Library"] = app.state.library.name
        response.headers["Content-Security-Policy"] = CONTENT_SECURITY_POLICY
        response.headers["X-Content-Type-Options"] = "nosniff"
        response.headers["Referrer-Policy"] = "no-referrer"
        response.headers["Cross-Origin-Resource-Policy"] = "same-origin"
        if request.url.path.startswith("/api/"):
            # A deleted article must not stay in the cache of the browser.
            response.headers["Cache-Control"] = "no-store"
        return response

    @app.exception_handler(AplombError)
    async def expected(_: Request, error: AplombError) -> JSONResponse:
        return JSONResponse(error.as_dict(), error.status)

    @app.exception_handler(RequestValidationError)
    async def invalid(_: Request, error: RequestValidationError) -> JSONResponse:
        return JSONResponse(
            {"code": "invalid_request", "message": "Cette demande est incomplète ou trop longue."},
            422,
        )

    web = settings.web_dir.resolve()

    @app.get("/{path:path}", include_in_schema=False)
    async def interface(path: str) -> Response:
        """Files of the interface. Any other address opens the interface itself."""
        file = (web / path).resolve()
        if path and file.is_relative_to(web) and file.is_file():
            cache = "public, max-age=31536000, immutable" if "assets/" in path else "no-cache"
            return FileResponse(file, headers={"Cache-Control": cache})
        if path.startswith(("api/", "assets/", "pdfjs/", "licences/")):
            raise HTTPException(404)
        index = web / "index.html"
        if not index.is_file():
            return JSONResponse(
                {
                    "code": "no_interface",
                    "message": "L’interface n’est pas construite. Lance « make setup », "
                    "puis recharge la page.",
                },
                503,
            )
        return FileResponse(index, headers={"Cache-Control": "no-cache"})

    return app


router = APIRouter()
RowId = Annotated[int, PathParam(ge=1, le=2**63 - 1)]  # what SQLite can hold


def _library(request: Request) -> Library:
    return request.app.state.library


def _importer(request: Request) -> Importer:
    return request.app.state.importer


@router.get("/health")
def health() -> dict:
    return {"status": "ok"}


@router.post("/imports", status_code=202)
def start_import(body: ImportRequest, request: Request) -> dict:
    return _importer(request).start(body.reference)


@router.get("/imports/{job_id}")
def import_status(job_id: str, request: Request) -> dict:
    return _importer(request).status(job_id)


@router.delete("/imports/{job_id}")
def cancel_import(job_id: str, request: Request) -> dict:
    return _importer(request).cancel(job_id)


@router.get("/encoder")
def encoder_status(request: Request) -> dict:
    return request.app.state.store.status()


@router.post("/encoder", status_code=202)
def download_encoder(request: Request) -> dict:
    return request.app.state.store.start()


@router.delete("/encoder")
def cancel_encoder(request: Request) -> dict:
    return request.app.state.store.cancel()


@router.post("/articles/{article_id}/search")
def search(article_id: RowId, body: SearchRequest, request: Request) -> list[dict]:
    return request.app.state.searcher.search(article_id, body.question)


@router.get("/articles/{article_id}/outline")
def outline_of_article(article_id: RowId, request: Request) -> list[dict]:
    """The sections the import recognised, each with the passage where its text begins."""
    return outline(_library(request).passages(article_id))


@router.get("/articles/{article_id}/marks")
def marks_of_article(article_id: RowId, request: Request) -> dict[str, dict]:
    """Where to read for each of the six reading marks. Places, not answers."""
    return marks(_library(request).passages(article_id))


@router.post("/articles/{article_id}/places")
def places_of_number(article_id: RowId, body: NumberRequest, request: Request) -> dict:
    """Every place where a number is printed. A POST: what the reader types stays out of the URL."""
    return places(body.number, _library(request).passages(article_id))


@router.get("/articles/{article_id}/questions")
def questions(article_id: RowId, request: Request) -> list[dict]:
    return _library(request).questions(article_id)


@router.delete(
    "/articles/{article_id}/questions/{question_id}", status_code=204, response_model=None
)
def forget_question(article_id: RowId, question_id: RowId, request: Request) -> None:
    question = _library(request).forget_question(article_id, question_id)
    if question is not None:
        request.app.state.writing.forget(article_id, question)


@router.get("/writing")
def writing_status(request: Request) -> dict:
    return request.app.state.writing.status()


@router.put("/writing")
def switch_writing(body: WritingRequest, request: Request) -> dict:
    return request.app.state.writing.switch(body.enabled)


@router.post("/articles/{article_id}/answers", status_code=202)
def write_answer(article_id: RowId, body: AnswerRequest, request: Request) -> dict:
    return request.app.state.writing.start(article_id, body.question, body.passage_ids)


@router.post("/articles/{article_id}/answers/kept")
def kept_answer(article_id: RowId, body: SearchRequest, request: Request) -> dict | None:
    """The answer already written for this question. A POST: a question never goes in an address."""
    return _library(request).answer(article_id, body.question)


@router.get("/answers/{job_id}")
def answer_status(job_id: str, request: Request) -> dict:
    return request.app.state.writing.job(job_id)


@router.delete("/answers/{job_id}")
def cancel_answer(job_id: str, request: Request) -> dict:
    return request.app.state.writing.cancel(job_id)


@router.get("/set-aside")
def set_aside(request: Request) -> dict:
    return _library(request).set_aside()


@router.get("/articles")
def articles(request: Request) -> list[dict]:
    return _library(request).articles()


@router.get("/articles/{article_id}")
def article(article_id: RowId, request: Request) -> dict:
    return _library(request).article(article_id)


@router.delete("/articles/{article_id}", status_code=204, response_model=None)
def delete_article(article_id: RowId, request: Request) -> None:
    _library(request).delete(article_id)
    request.app.state.writing.forget(article_id)


@router.get("/articles/{article_id}/identity")
def identity(article_id: RowId, request: Request) -> dict:
    return _library(request).identity(article_id)


@router.post("/articles/{article_id}/identity")
def refresh_identity(article_id: RowId, request: Request) -> dict:
    """Ask arXiv again. Nothing changes if it does not answer."""
    library, arxiv = _library(request), request.app.state.arxiv
    article = library.article(article_id)
    exact = Reference(article["arxiv_id"], article["version"])
    try:
        record = arxiv.fetch_record(exact, request.app.state.stopping)
        versions = arxiv.fetch_versions(exact.arxiv_id, request.app.state.stopping)
    except (AplombError, Cancelled) as error:
        raise UnavailableError(
            "refresh_failed",
            "arXiv n’a pas donné de réponse utilisable. La fiche affichée reste celle de la "
            "dernière consultation. Réessaie dans quelques minutes.",
        ) from error
    return library.update_identity(article_id, record, versions)


@router.get("/articles/{article_id}/passages")
def article_passages(article_id: RowId, request: Request) -> list[dict]:
    return _library(request).passages(article_id)


@router.get("/articles/{article_id}/pdf")
def article_pdf(article_id: RowId, request: Request) -> FileResponse:
    return FileResponse(
        _library(request).pdf(article_id),
        media_type="application/pdf",
        # The page reads it with PDF.js. Opened alone, it must not reach another PDF reader.
        headers={"Content-Disposition": "attachment"},
    )


@router.put("/articles/{article_id}/page")
def remember_page(article_id: RowId, body: PageRequest, request: Request) -> dict:
    return _library(request).remember_page(article_id, body.page)
