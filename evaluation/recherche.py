"""Pilot, step 5: compare the encoders on the annotated questions (docs/evaluation).

uv run python -m evaluation.recherche --pdf DIR --models DIR [--questions FILE] [--only NAME]

DIR of the PDFs holds one file per article, named by its SHA-256. DIR of the models holds one
folder per encoder, with `tokenizer.json` and `model.onnx`. Both stay out of the repository.
Each encoder runs in its own process, so that its memory is measured alone.
"""

from __future__ import annotations

import argparse
import hashlib
import json
import math
import re
import resource
import statistics
import subprocess
import sys
import time
import unicodedata
from collections import Counter
from collections.abc import Callable
from pathlib import Path

import numpy as np

from aplomb.encoder import E5_SMALL, Encoder, Model, Reranker
from aplomb.pdf.reading import read
from aplomb.search import SHOWN, best_scores, in_order, read_again, searchable, texts_of

HERE = Path(__file__).parent
QUESTIONS = HERE / "questions.json"
RESULTS = HERE / "resultats"
ENCODERS = {
    "e5-small": E5_SMALL,
    # What the application does: the same encoder, then a second reading of the 20 first passages.
    "e5-small+relecture": E5_SMALL,
    # Its card asks for no prefix, and takes the first token of the text.
    "gte": Model(
        name="Alibaba-NLP/gte-multilingual-base, ONNX by onnx-community",
        revision="2edbf5e672aab465f9ed4c154a8b61791c082c69",
        licence="Apache 2.0",
        files=(),
        query_prefix="",
        passage_prefix="",
        max_tokens=8192,
    ),
    "minilm": Model(
        name="sentence-transformers/all-MiniLM-L6-v2",
        revision="1110a243fdf4706b3f48f1d95db1a4f5529b4d41",
        licence="Apache 2.0",
        files=(),
        query_prefix="",
        passage_prefix="",
        max_tokens=256,
    ),
}


class FirstToken(Encoder):
    def _pool(self, hidden: np.ndarray, mask: np.ndarray) -> np.ndarray:
        return hidden[:, 0]


def words(text: str) -> list[str]:
    plain = unicodedata.normalize("NFD", text.lower())
    return re.findall(r"\w+", "".join(c for c in plain if not unicodedata.combining(c)))


class Bm25:
    """The usual word search, with its usual settings: k1 = 1.5, b = 0.75."""

    def __init__(self, texts: list[str]) -> None:
        self._bags = [Counter(words(text)) for text in texts]
        self._sizes = [sum(bag.values()) for bag in self._bags]
        self._mean = statistics.fmean(self._sizes)
        self._frequency = Counter(word for bag in self._bags for word in bag)

    def scores(self, question: str) -> np.ndarray:
        total = np.zeros(len(self._bags))
        for word in words(question):
            seen = self._frequency[word]
            weight = math.log(1 + (len(self._bags) - seen + 0.5) / (seen + 0.5))
            for i, bag in enumerate(self._bags):
                length = 1 - 0.75 + 0.75 * self._sizes[i] / self._mean
                total[i] += weight * bag[word] * 2.5 / (bag[word] + 1.5 * length)
        return total


def passages_of(article: dict, folder: Path) -> list[dict]:
    path = folder / f"{article['sha256']}.pdf"
    if hashlib.sha256(path.read_bytes()).hexdigest() != article["sha256"]:
        raise SystemExit(f"{path.name}: not the expected PDF")
    return read(path, 400, lambda done, total: None).passages


def find(passages: list[dict], expected: dict) -> int:
    """The place of an annotated passage. It must exist once, or the annotation is wrong."""
    found = [
        i
        for i, passage in enumerate(passages)
        if passage["page"] == expected["page"] and passage["text"].startswith(expected["debut"])
    ]
    if len(found) != 1:
        raise SystemExit(f"{expected}: {len(found)} passages")
    return found[0]


def measure(name: str, file: Path, pdfs: Path, models: Path) -> dict:
    data = json.loads(file.read_text(encoding="utf-8"))
    before = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    encoder = reranker = None
    if name != "bm25":
        kind = FirstToken if name == "gte" else Encoder
        encoder = kind(models / name.split("+")[0], ENCODERS[name])
    if name.endswith("+relecture"):
        reranker = Reranker(models / "e5-small", E5_SMALL)
    splitter = encoder or _NoLimit()
    rows, index_times, answer_times = [], {}, []
    for article in data["articles"]:
        passages = passages_of(article, pdfs)
        owners, texts = [], []
        for i, passage in enumerate(passages):
            if searchable(passage):
                for text in texts_of(passage, splitter):
                    owners.append(i)
                    texts.append(text)
        start = time.perf_counter()
        scores: Callable[[str], np.ndarray]
        if encoder:
            matrix = encoder.passages(texts)
            scores = lambda question, matrix=matrix: matrix @ encoder.question(question)  # noqa: E731
        else:
            scores = Bm25(texts).scores
        index_times[article["id"]] = round(time.perf_counter() - start, 2)
        for question in data["questions"]:
            if question["article"] != article["id"]:
                continue
            expected = {find(passages, one) for one in question["attendus"]}
            start = time.perf_counter()
            order = in_order(best_scores(owners, scores(question["question"])))
            if reranker:
                order = read_again(
                    question["question"], order, dict(enumerate(passages)), encoder, reranker
                )
            answer_times.append((time.perf_counter() - start) * 1000)
            ranks = [order.index(one) + 1 for one in expected if one in order]
            rows.append(
                {
                    "id": question["id"],
                    "rang": min(ranks, default=None),
                    "trouves": [
                        {
                            "page": passages[i]["page"],
                            "genre": passages[i]["kind"],
                            "debut": " ".join(passages[i]["text"].split()[:6]),
                            "attendu": i in expected,
                        }
                        for i in order[:SHOWN]
                    ],
                }
            )
    peak = resource.getrusage(resource.RUSAGE_SELF).ru_maxrss
    return {
        "questions": rows,
        "index_s": index_times,
        "reponse_ms": round(statistics.median(answer_times), 1),
        "memoire_max_mo": round(peak / 1024),
        "memoire_avant_mo": round(before / 1024),
    }


class _NoLimit:
    def fits(self, text: str) -> bool:
        return True


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--models", type=Path, required=True)
    parser.add_argument("--questions", type=Path, default=QUESTIONS)
    parser.add_argument("--only", choices=[*ENCODERS, "bm25"])
    options = parser.parse_args()
    if options.only:
        print(
            json.dumps(
                measure(options.only, options.questions, options.pdf, options.models),
                ensure_ascii=False,
            )
        )
        return
    questions = json.loads(options.questions.read_text(encoding="utf-8"))["questions"]
    answerable = [q["id"] for q in questions if q["attendus"]]
    results = {}
    for name in [*ENCODERS, "bm25"]:
        command = [sys.executable, "-m", "evaluation.recherche", "--only", name]
        command += ["--pdf", str(options.pdf), "--models", str(options.models)]
        command += ["--questions", str(options.questions)]
        output = subprocess.run(command, check=True, stdout=subprocess.PIPE).stdout
        results[name] = json.loads(output)
        ranks = {row["id"]: row["rang"] for row in results[name]["questions"]}
        found = [one for one in answerable if ranks[one] and ranks[one] <= SHOWN]
        results[name]["dans_les_5"] = f"{len(found)} sur {len(answerable)}"
        print(name, results[name]["dans_les_5"], {one: ranks[one] for one in answerable})
        print("  ", {k: v for k, v in results[name].items() if k != "questions"})
    RESULTS.mkdir(exist_ok=True)
    (RESULTS / options.questions.name.replace("questions", "recherche")).write_text(
        json.dumps(results, ensure_ascii=False, indent=1) + "\n", encoding="utf-8"
    )


if __name__ == "__main__":
    main()
