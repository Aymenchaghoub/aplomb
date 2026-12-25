# arxiv-rag-research-assistant

> [!WARNING]
> **This project is being rebuilt as Aplomb**, a local app to read one arXiv paper at a time.
>
> - **The former benchmark has been withdrawn.** Its scores were synthetic and measured nothing. They are [archived](archive/benchmark-synthetique/README.md) with a notice.
> - **The features described below are the old ones and are not guaranteed.** One known defect: an import can fetch a different paper from the one requested.
>
> The plan is in [`docs/cadrage-v1.md`](docs/cadrage-v1.md) (in French).

Retrieval-Augmented Generation (RAG) assistant for ArXiv papers, with ingestion, chunking, retrieval, chat, and evaluation workflows.

## What This Project Includes

- FastAPI backend for ingestion and question answering
- Streamlit frontend for chat and evaluation
- Multiple chunking strategies
- Dense, sparse, and hybrid retrieval components
- RAGAS-based evaluation utilities
- Docker Compose stack (`chroma`, `api`, `frontend`)

## Repository Layout

- `app/`: backend modules (API, ingestion, retrieval, generation, evaluation)
- `frontend/`: Streamlit UI
- `tests/`: unit and API tests
- `data/`: raw, processed, and evaluation data
- `docs/`: audit, decisions, and plan for the rebuild (in French)
- `archive/`: withdrawn synthetic benchmark, old notebooks, and old design system

## Quick Start

### 1. Install Dependencies

```bash
uv sync
```

### 2. Run The API Locally

```bash
uv run uvicorn app.api.main:app --reload --port 8001
```

### 3. Run The Streamlit UI

```bash
uv run streamlit run frontend/streamlit_app.py --server.address 127.0.0.1
```

### 4. Run With Docker Compose

```bash
docker compose up --build
```

The UI is on http://127.0.0.1:8501 and the API on http://127.0.0.1:8001. Every port listens on `127.0.0.1` only. The `.env` file is optional: copy `.env.example` to set your own keys. Its `LANGCHAIN_TRACING_V2=true` line is meant to send traces to LangSmith once you add a key: set it to `false` to keep your questions local.

> [!WARNING]
> If you ran an earlier version of this stack, back up your index before starting this one: `docker compose cp chroma:/data ./chroma-backup`. The previous Chroma image stored its data inside the container, not in the volume, and Compose replaces that container. Chroma 0.5.23 may not be able to read this backup: you may have to ingest the articles again.

Stop the containers and keep your data:

```bash
make docker-down
```

Stop the containers and permanently delete the indexed data. The command asks you to type `delete` first. The files in `data/` stay:

```bash
make docker-delete-data
```

PyTorch is installed in its CPU version, without any NVIDIA package.

## Main API Endpoints

- `POST /api/v1/ingest`: fetch an ArXiv paper, parse, chunk, and index it
- `POST /api/v1/chat`: answer a question with retrieved source chunks
- `GET /api/v1/collections`: list available Chroma collections
- `DELETE /api/v1/collection/{name}`: delete a collection

## RAGAS Metrics (One Line Each)

- `faithfulness`: measures whether the generated answer is supported by the retrieved context.
- `answer_relevancy`: measures how directly the answer addresses the user question.
- `context_recall`: measures whether the retrieved context contains the information needed for the ground truth answer.
- `context_precision`: measures how much of the retrieved context is actually relevant to answering the question.

## Known Limitations

- End-to-end quality depends on external services and model availability (Hugging Face inference and embedding downloads).
- Chunk quality and retrieval quality are sensitive to strategy and hyperparameters (`chunk_size`, overlap, `k`).
- Sentence chunking depends on local NLTK resources and may require first-run tokenizer downloads.
- RAGAS evaluation can be slow and expensive. Its scores have not been validated.

## Development Commands

```bash
docker run --rm -d -p 127.0.0.1:8000:8000 chromadb/chroma:0.5.23  # the tests need Chroma: a skipped test fails the run
uv run pytest tests/ -v
uv run ruff check .
uv run ruff format --check .
```

## License

This project is licensed under the [GNU Affero General Public License v3.0](LICENSE) only.

- The [license inventory](docs/licences/README.md) (in French) lists the installed packages, models, and fonts. Third-party components keep their own licenses.
- Two installed components, `regex` and the Intel MKL code inside PyTorch, raise a compatibility problem with the AGPL. Build the Docker images yourself: no prebuilt image is distributed, and sharing one would raise the same problem.
- The arXiv papers you import keep the license chosen by their authors.
