"""Compare the passages set aside as references with the ones a reader set aside (docs/evaluation).

uv run python -m evaluation.bibliographie --pdf DIR
"""

from __future__ import annotations

import argparse
import json
from pathlib import Path

from evaluation.recherche import HERE, RESULTS, find, passages_of


def expected(article: dict, passages: list[dict]) -> tuple[set[int], set[int]]:
    """The places of the references, and the places a reader could sort either way."""
    references = {
        i
        for first, last in article["references"]
        for i in range(find(passages, first), find(passages, last) + 1)
    }
    either = {find(passages, one) for one in article["notes"]}
    return references - either, either


def compare(article: dict, passages: list[dict]) -> dict:
    references, either = expected(article, passages)
    found = {i for i, passage in enumerate(passages) if passage["kind"] == "reference"}

    def show(places: set[int]) -> list[dict]:
        return [
            {"page": passages[i]["page"], "debut": " ".join(passages[i]["text"].split()[:6])}
            for i in sorted(places)
        ]

    return {
        "passages": len(passages),
        "references": len(references),
        "reconnues": len(found & references),
        "manquees": show(references - found),
        "ecartes_a_tort": show(found - references - either),
        "notes_ecartees": f"{len(found & either)} sur {len(either)}",
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--annotated", type=Path, default=HERE / "bibliographies-2.json")
    options = parser.parse_args()
    data = json.loads(options.annotated.read_text(encoding="utf-8"))
    results = {
        article["id"]: compare(article, passages_of(article, options.pdf))
        for article in data["articles"]
    }
    print(json.dumps(results, ensure_ascii=False, indent=1))
    (RESULTS / options.annotated.name).write_text(
        json.dumps(results, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
