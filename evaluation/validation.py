"""Score the search with the answers of the person who filled the sheet (docs/evaluation).

uv run python -m evaluation.validation

It reads published files only: no PDF, no model. The answers are never corrected, and a shown
passage that nobody judged stays unjudged.
"""

from __future__ import annotations

import json
import random

from aplomb.search import SHOWN
from evaluation.recherche import HERE, RESULTS

ANSWERS = HERE / "validation-recherche.json"  # as saved by the sheet of evaluation/feuille.py
QUESTIONS = HERE / "questions-nouveaux-articles.json"
OUT = RESULTS / "validation-recherche.json"
KEPT = "note stable (retenue)"
STRICT = {"oui"}
BROAD = {"oui", "partie"}
# A set used to tune a ranking, kept or rejected, is never counted as seen only once.
TUNING = ("questions", "questions-confirmation")
SEEN_ONCE = ("questions-nouveaux-articles", "questions-sans-titre-1", "questions-sans-titre-2")

Place = tuple[int, str]


def _read(path) -> dict:
    return json.loads(path.read_text(encoding="utf-8"))


def judged(question: dict, row: dict) -> list[Place]:
    """The passages of the sheet, in its order, as `to_judge` of `feuille.py` chose them."""
    shown = row["trouves"]
    if row["rang"] and row["rang"] <= SHOWN:
        return [next((one["page"], one["debut"]) for one in shown if one["attendu"])]
    first = (shown[0]["page"], shown[0]["debut"])
    expected = (question["attendus"][0]["page"], question["attendus"][0]["debut"])
    return random.Random(question["id"]).sample([first, expected], 2)


def found(row: dict, verdicts: dict[Place, str], accepted: set[str]) -> bool | None:
    """Whether an accepted passage is shown. None when only an unjudged one could tell."""
    given = [verdicts.get((one["page"], one["debut"])) for one in row["trouves"][:SHOWN]]
    if any(verdict in accepted for verdict in given):
        return True
    return False if all(verdict in {"oui", "partie", "non"} for verdict in given) else None


def _score(values: list[bool | None]) -> dict:
    return {
        "trouvees": values.count(True),
        "ratees": values.count(False),
        "non_jugees": values.count(None),
        "questions": len(values),
    }


def groups() -> dict:
    """The provisional score of each group, with the last reading of the articles."""
    rows = [row for row in _read(RESULTS / "notes.json")["questions"] if row["a_une_reponse"]]

    def count(names: tuple[str, ...]) -> dict:
        kept = [row for row in rows if row["jeu"] in names]
        return {
            "trouvees": sum(row["trouve"] for row in kept),
            "questions": len(kept),
            "articles": len({row["article"] for row in kept}),
        }

    marks = _read(RESULTS / "reperes.json")["bilan"]
    return {
        "vues_une_seule_fois": count(SEEN_ONCE),
        "dont_jugees_par_une_personne": count(SEEN_ONCE[:1]),
        "dont_provisoires": count(SEEN_ONCE[1:]),
        "reglage": count(TUNING),
        "guidees": {
            "trouvees": marks["ensemble"],
            "questions": marks["paires_avec_reponse"],
            "articles": count(("questions-reperes",))["articles"],
        },
    }


def results() -> dict:
    answers = _read(ANSWERS)
    rows = _read(RESULTS / "recherche-nouveaux-articles.json")["nouveaux-articles"][KEPT]
    rows = {row["id"]: row for row in rows["questions"]}
    passages, scores = [], []
    for question in _read(QUESTIONS)["questions"]:
        name, row = question["id"], rows[question["id"]]
        expected = {(one["page"], one["debut"]) for one in question["attendus"]}
        shown = [(one["page"], one["debut"]) for one in row["trouves"][:SHOWN]]
        verdicts = {}
        for letter, place in zip("AB", judged(question, row), strict=False):
            verdicts[place] = answers[f"{name}-{letter}"]
            passages.append(
                {
                    "id": f"{name}-{letter}",
                    "page": place[0],
                    "debut": place[1],
                    "annotation": "attendu" if place in expected else "non attendu",
                    "personne": verdicts[place],
                    "rang": shown.index(place) + 1 if place in shown else None,
                }
            )
        scores.append(
            {
                "id": name,
                "strict": found(row, verdicts, STRICT),
                "large": found(row, verdicts, BROAD),
                "affiches_non_juges": sum(place not in verdicts for place in shown),
            }
        )

    def agree(accepted: set[str]) -> int:
        return sum((p["annotation"] == "attendu") == (p["personne"] in accepted) for p in passages)

    return {
        "statut": "31 passages jugés par une seule personne",
        "accord": {
            "passages": len(passages),
            "en_partie_compte_comme_oui": agree(BROAD),
            "oui_seulement": agree(STRICT),
        },
        "score": {
            "strict": _score([one["strict"] for one in scores]),
            "large": _score([one["large"] for one in scores]),
            "passages_affiches": SHOWN * len(scores),
            "affiches_non_juges": sum(one["affiches_non_juges"] for one in scores),
        },
        "groupes": groups(),
        "passages": passages,
        "questions": scores,
    }


def main() -> None:
    found_now = results()
    text = json.dumps(found_now, ensure_ascii=False, indent=1) + "\n"
    OUT.write_text(text, encoding="utf-8")
    print(json.dumps({k: found_now[k] for k in ("accord", "score", "groupes")}, indent=1))


if __name__ == "__main__":
    main()
