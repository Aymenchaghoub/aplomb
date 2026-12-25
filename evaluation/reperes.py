"""Measure the sections shown for the six reading marks (docs/evaluation).

uv run python -m evaluation.reperes --pdf DIR --models DIR
"""

from __future__ import annotations

import argparse
import json
import statistics
from pathlib import Path

from aplomb.marks import chosen_sections
from aplomb.search import SHOWN
from evaluation.recherche import HERE, RESULTS, find, measure, passages_of

QUESTIONS = HERE / "questions-reperes.json"


def shown(passages: list[dict]) -> dict[str, dict]:
    """For each mark: the titles, the places inside these sections, and what they weigh."""
    text = {i: len(p["text"]) for i, p in enumerate(passages) if p["kind"] != "reference"}
    found = {}
    for mark, sections in chosen_sections(passages).items():
        inside = {at for one in sections for at in range(one.first, one.end)} & set(text)
        found[mark] = {
            "titres": [one.title for one in sorted(sections, key=lambda one: one.first)],
            "places": inside,
            "pages": len({passages[at]["page"] for at in inside}),
            "part": round(sum(text[at] for at in inside) / sum(text.values()), 3),
        }
    return found


def compare(data: dict, pdfs: Path, ranks: dict[str, int | None]) -> list[dict]:
    rows = []
    for article in data["articles"]:
        passages = passages_of(article, pdfs)
        marks = shown(passages)
        for question in data["questions"]:
            if question["article"] != article["id"]:
                continue
            mark = marks[question["type"]]
            expected = {find(passages, one) for one in question["attendus"]}
            rank = ranks[question["id"]]
            rows.append(
                {
                    "id": question["id"],
                    "sections": mark["titres"],
                    "pages": mark["pages"],
                    "part": mark["part"],
                    "attendus": len(expected),
                    "attendus_dans_les_sections": len(expected & mark["places"]),
                    "rang_recherche": rank,
                    "trouve_par_la_recherche": rank is not None and rank <= SHOWN,
                }
            )
    return rows


def summary(rows: list[dict]) -> dict:
    answered = [row for row in rows if row["attendus"]]
    with_sections = [row for row in answered if row["sections"]]
    good = [row for row in with_sections if row["attendus_dans_les_sections"]]
    without = [row for row in answered if not row["sections"]]
    return {
        "paires_avec_reponse": len(answered),
        "sections_montrees": len(with_sections),
        "sections_justes": len(good),
        "ensemble": len(good) + sum(row["trouve_par_la_recherche"] for row in without),
        "recherche_seule": sum(row["trouve_par_la_recherche"] for row in answered),
        "part_mediane": statistics.median(row["part"] for row in with_sections),
        "pages_medianes": statistics.median(row["pages"] for row in with_sections),
        "sans_reponse": len(rows) - len(answered),
        "sans_reponse_mais_sections": sum(
            bool(row["sections"]) for row in rows if not row["attendus"]
        ),
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--models", type=Path, required=True)
    options = parser.parse_args()
    data = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    search = measure("e5-small+relecture", QUESTIONS, options.pdf, options.models)
    rows = compare(data, options.pdf, {row["id"]: row["rang"] for row in search["questions"]})
    results = {"bilan": summary(rows), "paires": rows, "recherche": search}
    (RESULTS / "reperes.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(json.dumps(results["bilan"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
