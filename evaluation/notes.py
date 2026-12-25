"""Does a low score of the second reading announce a failure? (docs/evaluation)

uv run python -m evaluation.notes --pdf DIR --models DIR
"""

from __future__ import annotations

import argparse
import json
from concurrent.futures import ProcessPoolExecutor
from pathlib import Path

from aplomb.encoder import Reranker
from aplomb.search import SHOWN
from evaluation import recherche

SETS = (
    "questions.json",
    "questions-confirmation.json",
    "questions-nouveaux-articles.json",
    "questions-sans-titre-1.json",
    "questions-sans-titre-2.json",
    "questions-reperes.json",
)
PRECISION = 0.8  # share of the warnings that must fall on a real failure
LEAST = 1 / 3  # share of the failures that must be announced


def scores_of(name: str, pdfs: Path, models: Path) -> list[dict]:
    """The best score given to each question, and whether an expected passage was shown."""
    noted: list[float] = []

    class Noting(Reranker):
        def scores(self, question: str, texts: list[str]) -> list[float]:
            found = super().scores(question, texts)
            noted.append(max(found))
            return found

    recherche.Reranker = Noting
    file = recherche.HERE / name
    rows = recherche.measure("e5-small+relecture", file, pdfs, models)["questions"]
    best = dict(zip([row["id"] for row in rows], noted, strict=True))
    questions = {q["id"]: q for q in json.loads(file.read_text(encoding="utf-8"))["questions"]}
    return [
        {
            "id": row["id"],
            "jeu": name.removesuffix(".json"),
            "article": questions[row["id"]]["article"],
            "note": round(best[row["id"]], 3),
            "a_une_reponse": bool(questions[row["id"]]["attendus"]),
            "trouve": row["rang"] is not None and row["rang"] <= SHOWN,
        }
        for row in rows
    ]


def threshold(rows: list[dict]) -> float | None:
    """The highest one whose warnings are right often enough. It announces the most failures."""
    for limit in sorted({row["note"] for row in rows}, reverse=True):
        warned = [row for row in rows if row["note"] <= limit]
        if sum(not row["trouve"] for row in warned) >= PRECISION * len(warned):
            return limit
    return None


def judge(rows: list[dict]) -> dict:
    """Each article is judged with the threshold of the others."""
    failures = [row for row in rows if not row["trouve"]]
    successes = [row for row in rows if row["trouve"]]
    pairs = [(bad["note"], good["note"]) for bad in failures for good in successes]
    warned = []
    limits = {}
    for article in dict.fromkeys(row["article"] for row in rows):
        limit = threshold([row for row in rows if row["article"] != article])
        limits[article] = limit
        warned += [
            row
            for row in rows
            if row["article"] == article and limit is not None and row["note"] <= limit
        ]
    right = sum(not row["trouve"] for row in warned)
    return {
        "questions": len(rows),
        "echecs": len(failures),
        # 0.5: the score says nothing. 1: each failure is below each success.
        "echec_sous_succes": round(sum((a < b) + (a == b) / 2 for a, b in pairs) / len(pairs), 3),
        "avertissements": len(warned),
        "avertissements_justes": right,
        "fiable": bool(warned)
        and right >= PRECISION * len(warned)
        and right >= LEAST * len(failures),
        "seuils": limits,
    }


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--models", type=Path, required=True)
    options = parser.parse_args()
    with ProcessPoolExecutor(3) as pool:
        jobs = [pool.submit(scores_of, name, options.pdf, options.models) for name in SETS]
        rows = [row for job in jobs for row in job.result()]
    results = {"bilan": judge([row for row in rows if row["a_une_reponse"]]), "questions": rows}
    (recherche.RESULTS / "notes.json").write_text(
        json.dumps(results, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )
    print(json.dumps(results["bilan"], ensure_ascii=False, indent=1))


if __name__ == "__main__":
    main()
