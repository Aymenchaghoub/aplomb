.PHONY: setup run test lint docker-up docker-down docker-delete-data fixture-pdf

# Install the dependencies and build the interface.
setup:
	uv sync
	cd web && npm ci && npm run build

# Start Aplomb on http://127.0.0.1:8400
run:
	uv run python -m aplomb

test:
	uv run pytest -n auto
	cd web && npm run check && npm run build && npm run test:browser

lint:
	uv run ruff check . && uv run ruff format --check .

docker-up:
	docker compose up --build

docker-down:
	docker compose down

# Deletes the volume, so the whole library. Asks for confirmation first.
docker-delete-data:
	@echo "This stops the container and permanently deletes the volumes of this Compose project:"
	@docker compose config --volumes | sed 's/^/  - /'
	@printf 'Type "delete" to confirm: '; read -r answer; \
	if [ "$$answer" = "delete" ]; then docker compose down --volumes; \
	else echo "Cancelled. Nothing was deleted."; exit 1; fi

# Pinned TeX Live image: the same source always gives the same PDF.
TEXLIVE_IMAGE = registry.gitlab.com/islandoftex/images/texlive:TL2025-2025-08-10-small@sha256:efbc891a16fec59bf53d33f1e0a845b9964da2bfce4795eefd33b0a402c811f2
LATEX = pdflatex -halt-on-error -interaction=nonstopmode -output-directory=/tmp fixture.tex

fixture-pdf:
	docker run --rm --network none --user "$$(id -u):$$(id -g)" \
		-v "$(CURDIR)/tests/fixtures/pdf:/work:z" -w /work $(TEXLIVE_IMAGE) \
		sh -c "$(LATEX) && $(LATEX) && cp /tmp/fixture.pdf fixture.pdf"

