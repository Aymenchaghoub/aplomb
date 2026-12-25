"""A library already full of invented articles, to test it with 100 of them."""

from __future__ import annotations

import pymupdf

from aplomb.arxiv import Record
from aplomb.library import Library
from aplomb.pdf.reading import Reading

TOPICS = ["Relays", "Gates", "Layers", "Tokens", "Graphs", "Rewards", "Prompts", "Kernels"]
AIMS = ["Low-Cost Translation", "Long Documents", "Small Devices", "Noisy Speech", "Rare Words"]
NAMES = ["Ada Fictive", "Bruno Inventé", "Chloé Exemple", "Dario Essai", "Élise Modèle"]


def _pdf(number: int, pages: int) -> bytes:
    with pymupdf.open() as pdf:
        for page in range(1, pages + 1):
            pdf.new_page().insert_text((72, 100), f"Invented article {number}, page {page}.")
        return pdf.tobytes()


def fill(library: Library, count: int) -> None:
    for number in range(1, count + 1):
        pages = 3 + number * 7 % 48
        file = library.settings.import_dir / "pile.pdf"
        file.write_bytes(_pdf(number, pages))
        topic, aim = TOPICS[number % len(TOPICS)], AIMS[number % len(AIMS)]
        day = f"2025-01-{1 + number % 28:02}T10:00:00Z"
        record = Record(
            arxiv_id=f"2501.{number:05}",
            version=1 + number % 3,
            title=f"{topic} for {aim}, Invented Study {number}",
            authors=[NAMES[(number + i) % len(NAMES)] for i in range(1 + number % 5)],
            abstract="An invented abstract.",
            comment=None,
            first_date=day,
            version_date=day,
            category="cs.CL",
        )
        article_id, _ = library.add(record, None, file, Reading(pages, None, []))
        if number % 3 == 0:
            library.remember_page(article_id, 1 + number % pages)
