# /// script
# requires-python = ">=3.11,<3.12"
# dependencies = ["pymupdf==1.24.14"]
# ///
"""PROTOTYPE, throwaway (issues #9 and #10). Write the PyMuPDF positions to public/."""

from __future__ import annotations

import hashlib
import json
from itertools import groupby
from pathlib import Path

import pymupdf
from layout import UncertainError, raw, read_chars, read_table, restore, union

HERE = Path(__file__).parent
FIXTURE_DIR = HERE.parents[1] / "tests" / "fixtures" / "pdf"
PUBLIC = HERE / "public"
SENTENCES = {
    "simple_sentence": "Phrase simple",
    "two_lines": "Passage sur deux lignes",
    "repeated_text": "Texte répété, 2e exemplaire",
    "ligature": "Ligatures",
    "hyphenated_word": "Mot coupé",
}
# 1706.03762v7, never versioned: put it in local/attention.pdf to try it.
ATTENTION = HERE / "local" / "attention.pdf"
ATTENTION_SHA256 = "bdfaa68d8984f0dc02beaca527b76f207d99b666d31d1da728ee0728182df697"


def locate(page: pymupdf.Page, title: str, wanted: str, occurrence: int = 1) -> dict:
    """Pick a passage by its rank in the extracted characters, one box per line.

    Spaces are ignored to find it: an annotation read from an image cannot know them.
    """
    stream = read_chars(page)
    printed = [char for char in stream if char and not char.is_space]
    text = "".join(char.text[0] for char in printed)
    needle = "".join(wanted.split())
    start = -1
    for _ in range(occurrence):
        start = text.index(needle, start + 1)
    selected = printed[start : start + len(needle)]
    extract = stream[selected[0].index : selected[-1].index + 1]
    restored, problem = restore(extract)
    lines = groupby(selected, key=lambda char: char.line)
    return {
        "title": title,
        "page": page.number + 1,
        "occurrence": occurrence,
        "status": "uncertain" if problem else "located",
        "reason": problem,
        "raw_text": raw(extract),
        "restored_text": restored,
        "rects": [union(list(line)) for _, line in lines],
    }


def cells(page: pymupdf.Page, caption: str) -> dict[str, dict]:
    """One passage per position of the table, with the row and the headers that identify it."""
    try:
        table = read_table(page, caption)
    except UncertainError as error:
        return {
            "table": {
                "title": caption,
                "page": page.number + 1,
                "status": "uncertain",
                "reason": str(error),
            }
        }
    found = {}
    for number, row in enumerate(table["rows"], 1):
        for cell in row["cells"]:
            columns = [table["columns"][i] for i in cell["columns"]]
            names = [
                f"{c['group']['raw_text'] if c['group'] else ''} {c['leaf']['raw_text']}"
                for c in columns
            ]
            label = row["label"]["raw_text"] if row["label"] else "?"
            passage = {
                "title": f"{label} · {' + '.join(names).strip()}",
                "page": page.number + 1,
                "occurrence": 1,
                "raw_text": "",
                "restored_text": "",
                "rects": [],
                **cell,
            }
            if len(columns) == 1:
                passage["cell"] = {
                    "row": row["label"],
                    "column": columns[0]["leaf"],
                    "group": columns[0]["group"],
                    "group_rule": columns[0]["group_rule"],
                }
            found[f"r{number}c{'-'.join(str(i + 1) for i in cell['columns'])}"] = passage
    return found


def to_pdf(value, matrix: pymupdf.Matrix):
    """Turn every box into PDF coordinates, with the inverse of the page transformation."""
    if isinstance(value, pymupdf.Rect):
        return [round(number, 4) for number in value * matrix]
    if isinstance(value, dict):
        return {key: to_pdf(item, matrix) for key, item in value.items()}
    if isinstance(value, list):
        return [to_pdf(item, matrix) for item in value]
    return value


def document(name: str, title: str, pdf_bytes: bytes, build) -> dict:
    with pymupdf.open(stream=pdf_bytes, filetype="pdf") as pdf:
        passages = {
            key: to_pdf(passage, ~pdf[passage["page"] - 1].transformation_matrix)
            for key, passage in build(pdf).items()
        }
    (PUBLIC / f"{name}.pdf").write_bytes(pdf_bytes)
    # Same pages, different fingerprint: a PDF comment is added after the end of the file.
    (PUBLIC / f"{name}-other.pdf").write_bytes(pdf_bytes + b"%\n")
    return {"title": title, "sha256": hashlib.sha256(pdf_bytes).hexdigest(), "passages": passages}


def build_fixture(pdf: pymupdf.Document) -> dict[str, dict]:
    expected = json.loads((FIXTURE_DIR / "expected.json").read_text(encoding="utf-8"))["cases"]
    found = {
        name: locate(
            pdf[expected[name]["page"] - 1],
            title,
            expected[name]["raw_text"],
            expected[name]["occurrence"],
        )
        for name, title in SENTENCES.items()
    }
    exponent = expected["superscript"]
    found["exponent"] = locate(pdf[1], "Exposant dans une phrase", exponent["raw_text"])
    # The wrong copy of the repeated text, only used by measure.ts as a trap.
    found["wrong_copy"] = locate(pdf[0], "", expected["repeated_text"]["raw_text"], 1)
    return found | cells(pdf[1], "Table 1")


def build_attention(pdf: pymupdf.Document) -> dict[str, dict]:
    annotation = HERE / "local" / "annotations" / "attention.json"
    wanted = (
        json.loads(annotation.read_text(encoding="utf-8"))["passages"]
        if annotation.exists()
        else {}
    )
    found = {
        name: locate(pdf[case["page"] - 1], case["title"], case["raw_text"])
        for name, case in wanted.items()
    }
    return found | cells(pdf[7], "Table 2")


def main() -> None:
    # The default boxes are taller than the line pitch and would cover neighbouring lines.
    pymupdf.TOOLS.set_small_glyph_heights(True)
    PUBLIC.mkdir(exist_ok=True)
    documents = {
        "fixture": document(
            "fixture", "PDF de test", (FIXTURE_DIR / "fixture.pdf").read_bytes(), build_fixture
        )
    }
    if ATTENTION.exists():
        pdf_bytes = ATTENTION.read_bytes()
        if hashlib.sha256(pdf_bytes).hexdigest() != ATTENTION_SHA256:
            raise SystemExit("local/attention.pdf is not 1706.03762v7")
        documents["attention"] = document(
            "attention", "Attention, v7 (local)", pdf_bytes, build_attention
        )
    positions = {"extractor": f"PyMuPDF {pymupdf.VersionBind}", "documents": documents}
    text = json.dumps(positions, indent=2, ensure_ascii=False)
    (PUBLIC / "positions.json").write_text(text + "\n", encoding="utf-8")
    for name, content in documents.items():
        states = [passage["status"] for passage in content["passages"].values()]
        print(name, {state: states.count(state) for state in sorted(set(states))})


if __name__ == "__main__":
    main()
