.PHONY: setup dev docker-up docker-down test lint ingest benchmark fixture-pdf

setup:
	uv sync

dev:
	uv run uvicorn app.api.main:app --reload

docker-up:
	docker compose up --build

docker-down:
	docker compose down -v

test:
	uv run pytest tests/ -v

lint:
	uv run ruff check . && uv run ruff format --check .

ingest:
	curl -X POST localhost:8001/api/v1/ingest

benchmark:
	uv run python -m app.evaluation.run_benchmark

# Pinned TeX Live image: the same source always gives the same PDF.
TEXLIVE_IMAGE = registry.gitlab.com/islandoftex/images/texlive:TL2025-2025-08-10-small@sha256:efbc891a16fec59bf53d33f1e0a845b9964da2bfce4795eefd33b0a402c811f2
LATEX = pdflatex -halt-on-error -interaction=nonstopmode -output-directory=/tmp fixture.tex

fixture-pdf:
	docker run --rm --network none --user "$$(id -u):$$(id -g)" \
		-v "$(CURDIR)/tests/fixtures/pdf:/work:z" -w /work $(TEXLIVE_IMAGE) \
		sh -c "$(LATEX) && $(LATEX) && cp /tmp/fixture.pdf fixture.pdf"

