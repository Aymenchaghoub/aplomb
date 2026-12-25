.PHONY: web run setup dev docker-up docker-down docker-delete-data test lint ingest fixture-pdf

setup:
	uv sync

# Aplomb: build the interface, then start the application on http://127.0.0.1:8400
web:
	cd web && npm ci && npm run build

run:
	uv run python -m aplomb

dev:
	uv run uvicorn app.api.main:app --reload

docker-up:
	docker compose up --build

docker-down:
	docker compose down

# Deletes the volumes, so the whole Chroma index. Asks for confirmation first.
docker-delete-data:
	@echo "This stops the containers and permanently deletes the volumes of this Compose project:"
	@docker compose config --volumes | sed 's/^/  - /'
	@printf 'Type "delete" to confirm: '; read -r answer; \
	if [ "$$answer" = "delete" ]; then docker compose down --volumes; \
	else echo "Cancelled. Nothing was deleted."; exit 1; fi

test:
	uv run pytest tests/ -v

lint:
	uv run ruff check . && uv run ruff format --check .

ingest:
	curl -X POST localhost:8001/api/v1/ingest

# Pinned TeX Live image: the same source always gives the same PDF.
TEXLIVE_IMAGE = registry.gitlab.com/islandoftex/images/texlive:TL2025-2025-08-10-small@sha256:efbc891a16fec59bf53d33f1e0a845b9964da2bfce4795eefd33b0a402c811f2
LATEX = pdflatex -halt-on-error -interaction=nonstopmode -output-directory=/tmp fixture.tex

fixture-pdf:
	docker run --rm --network none --user "$$(id -u):$$(id -g)" \
		-v "$(CURDIR)/tests/fixtures/pdf:/work:z" -w /work $(TEXLIVE_IMAGE) \
		sh -c "$(LATEX) && $(LATEX) && cp /tmp/fixture.pdf fixture.pdf"

