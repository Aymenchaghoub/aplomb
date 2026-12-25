r"""Pilot, step 6: write the answers with a local model, and keep what the control did of them.

uv run python -m evaluation.redaction --model NAME --pdf DIR --models DIR --questions FILE \
    --out FILE

The passages given to the model are the ones the application would show. The answers are judged by
a person afterwards: nothing here says that an answer is right.
"""

from __future__ import annotations

import argparse
import json
import threading
import time
from pathlib import Path

import numpy as np

from aplomb.answer import INSTRUCTIONS, InvalidOutputError, assemble, parse, prompt, shape
from aplomb.encoder import E5_SMALL, Encoder, Reranker
from aplomb.ollama import Ollama, WriterError
from aplomb.search import SHOWN, best_scores, in_order, read_again, searchable, texts_of
from evaluation.recherche import find, passages_of

TITLES = {
    "attention": "Attention Is All You Need",
    "gcn": "Semi-Supervised Classification with Graph Convolutional Networks",
    "ppo": "Proximal Policy Optimization Algorithms",
    "qlora": "QLoRA: Efficient Finetuning of Quantized LLMs",
}


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--model", required=True)
    parser.add_argument("--address", default="http://127.0.0.1:11434")
    parser.add_argument("--only", nargs="*")
    for name in ("pdf", "models", "questions", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    options = parser.parse_args()
    folder = options.models / "e5-small"
    encoder, reranker = Encoder(folder, E5_SMALL), Reranker(folder, E5_SMALL)
    writer = Ollama(options.address, options.model, longest_wait=600)
    data = json.loads(options.questions.read_text(encoding="utf-8"))
    results = []
    for article in data["articles"]:
        passages = [
            {**passage, "id": i} for i, passage in enumerate(passages_of(article, options.pdf))
        ]
        owners, texts = [], []
        for passage in passages:
            if searchable(passage):
                for text in texts_of(passage, encoder):
                    owners.append(passage["id"])
                    texts.append(text)
        matrix = encoder.passages(texts)
        for one in data["questions"]:
            if one["article"] != article["id"] or (options.only and one["id"] not in options.only):
                continue
            question = one["question"]
            scores = np.asarray(matrix @ encoder.question(question))
            order = in_order(best_scores(owners, scores))
            order = read_again(question, order, dict(enumerate(passages)), encoder, reranker)
            given = [passages[i] for i in order[:SHOWN]]
            expected = {find(passages, place) for place in one["attendus"]}
            result = {
                "id": one["id"],
                "question": question,
                "attendu_fourni": bool(expected & {p["id"] for p in given}),
                "sans_reponse": not expected,
            }
            start = time.perf_counter()
            try:
                text, cost = writer.write(
                    INSTRUCTIONS,
                    prompt(question, TITLES[article["id"]], given),
                    shape(len(given)),
                    threading.Event(),
                )
                result |= {"brut": text, "cout": cost}
                claims, abstention, part = parse(text, cost)
                answer, trace = assemble(question, claims, abstention, part, given, passages)
                result |= {"reponse": answer, "trace": trace}
            except (WriterError, InvalidOutputError) as error:
                result["panne"] = getattr(error, "reason", str(error))
            result["secondes"] = round(time.perf_counter() - start, 1)
            results.append(result)
            _print(result)
            options.out.write_text(
                json.dumps(
                    {"modele": options.model, "resultats": results}, ensure_ascii=False, indent=1
                )
                + "\n",
                encoding="utf-8",
            )


def _print(result: dict) -> None:
    print(f"\n{result['id']} [{result['secondes']} s] {result['question']}")
    print("  passage attendu fourni :", result["attendu_fourni"], result.get("cout"))
    if "panne" in result:
        print("  PANNE", result["panne"], result.get("brut", "")[:300])
        return
    print("  ", result["reponse"]["state"], "| manque :", result["reponse"]["missing"])
    for item in result["trace"]:
        claim = item["claim"]
        place = " / ".join(filter(None, (claim["row"], claim["group"], claim["column"])))
        print(
            f"   [{item['status']}] p{claim['passage']} {claim['sentence']}",
            f"<{place}> {claim['value']} {item['reason']}",
        )


if __name__ == "__main__":
    main()
