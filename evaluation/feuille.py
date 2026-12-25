"""Write the sheet on which a person validates the last measure of the search, in 20 minutes.

uv run python -m evaluation.feuille --pdf DIR --out FILE

One page without network and without dependency. It holds whole passages of the articles: keep it
out of the repository. The answers stay in the browser until the person saves them in a file.
They never replace the annotations by themselves.
"""

from __future__ import annotations

import argparse
import json
import random
from html import escape
from pathlib import Path

from aplomb.search import SHOWN
from evaluation.recherche import HERE, RESULTS, find, passages_of

QUESTIONS = HERE / "questions-nouveaux-articles.json"
MEASURE = RESULTS / "recherche-nouveaux-articles.json"
KEPT = "note stable (retenue)"
NAMES = {
    "bert": "BERT",
    "vit": "Vision Transformer",
    "adam": "Adam",
    "gw": "Ondes gravitationnelles",
}

PAGE = """<!doctype html>
<html lang="fr">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>Aplomb : valider la recherche</title>
<style>
  body {{ font: 1rem/1.5 system-ui, sans-serif; color: #10312f; background: #edf5f2;
         max-width: 46rem; margin: 0 auto; padding: 2rem 1rem 6rem; }}
  h1 {{ line-height: 1.2; }} h2 {{ margin-top: 3rem; }}
  fieldset {{ background: #fff; border: 1px solid #c9ddd7; border-radius: .5rem;
             margin: 1rem 0; padding: 1rem; }}
  blockquote {{ margin: .5rem 0; padding: .5rem 1rem; border-left: 4px solid #0f4a46;
               background: #f6faf8; }}
  legend {{ font-weight: 700; padding: 0 .4rem; }}
  li {{ margin: .3rem 0; }}
  label {{ display: inline-block; margin: .3rem 1rem .3rem 0; }}
  input[type=text] {{ width: 100%; box-sizing: border-box; padding: .4rem; font: inherit; }}
  footer {{ position: fixed; inset: auto 0 0; background: #0f4a46; color: #fff; padding: .8rem; }}
  button {{ font: inherit; padding: .4rem 1rem; }}
</style>
<h1>Valider la recherche</h1>
<p>Vingt-quatre questions sur quatre articles, et {count} passages à juger. Compte 20 minutes, soit
une demi-minute par passage. Les questions et les réponses attendues viennent d’agents d’IA : c’est
ton avis qui compte.</p>
<ol>
  <li>Lis la question, puis le passage.</li>
  <li>Ce passage répond-il à la question, même en partie ? Coche ta réponse.</li>
  <li>Pour un tableau, ouvre la page : seul son titre est écrit ici.</li>
  <li>Si tu hésites plus d’une minute, coche « Je ne sais pas » et continue.</li>
  <li>À la fin, enregistre le fichier. Tes réponses ne quittent pas ce navigateur.</li>
</ol>
<p>Les passages viennent de la recherche ou des annotations. La page ne dit pas d’où vient chacun,
pour ne pas t’influencer.</p>
<form>
{body}
</form>
<footer><button type="button">Enregistrer mes réponses</button> <span role="status"></span></footer>
<script>
  const form = document.querySelector("form");
  const state = document.querySelector("[role=status]");
  const key = "aplomb-validation-recherche";
  const fields = () => [...form.elements].filter((field) => field.name);
  const read = () => Object.fromEntries(new FormData(form));
  const count = () => {{
    const names = new Set(fields().filter((f) => f.type === "radio").map((f) => f.name));
    const done = Object.keys(read()).filter((name) => names.has(name)).length;
    state.textContent = `${{done}} passages jugés sur ${{names.size}}`;
  }};
  try {{
    const saved = JSON.parse(localStorage.getItem(key) ?? "{{}}");
    for (const field of fields())
      if (field.type === "radio") field.checked = saved[field.name] === field.value;
      else field.value = saved[field.name] ?? "";
  }} catch {{}}
  form.addEventListener("input", () => {{
    localStorage.setItem(key, JSON.stringify(read()));
    count();
  }});
  document.querySelector("button").addEventListener("click", () => {{
    const file = new Blob([JSON.stringify(read(), null, 2)], {{ type: "application/json" }});
    const link = document.createElement("a");
    link.href = URL.createObjectURL(file);
    link.download = "validation-recherche.json";
    link.click();
  }});
  count();
</script>
</html>
"""


def to_judge(question: dict, row: dict, passages: list[dict]) -> list[int]:
    """The first passage counted as right. For a failure: the first one shown, and the expected."""
    expected = [find(passages, one) for one in question["attendus"]]
    if row["rang"] and row["rang"] <= SHOWN:
        right = next(one for one in row["trouves"] if one["attendu"])
        return [next(i for i in expected if _is(passages[i], right))]
    first = next(i for i, passage in enumerate(passages) if _is(passage, row["trouves"][0]))
    return random.Random(question["id"]).sample([first, expected[0]], 2)


def _is(passage: dict, shown: dict) -> bool:
    words = " ".join(passage["text"].split()[:6])
    return passage["page"] == shown["page"] and words == shown["debut"]


def _question(question: dict, article: dict, judged: list[dict]) -> str:
    name = escape(question["id"])
    asked = escape(question["question"]).replace(" ?", "&nbsp;?")
    choices = [("oui", "Oui"), ("partie", "En partie"), ("non", "Non"), ("?", "Je ne sais pas")]
    parts = [f"<fieldset><legend>{name}</legend><p><strong>{asked}</strong>"]
    for letter, passage in zip("AB", judged, strict=False):
        table = " (tableau : ouvre la page)" if passage["kind"] == "table" else ""
        link = f"https://arxiv.org/pdf/{article['arxiv']}#page={passage['page']}"
        parts.append(
            f"<p>Passage {letter}, <a href='{link}' target='_blank' rel='noreferrer'>"
            f"page {passage['page']}</a>{table}</p>"
            f"<blockquote lang='en'>{escape(passage['text'])}</blockquote><div>Répond-il ? "
        )
        parts += [
            f"<label><input type='radio' name='{name}-{letter}' value='{value}'> {text}</label>"
            for value, text in choices
        ]
        parts.append("</div>")
    parts.append(
        f"<label style='display:block'>Remarque, si besoin"
        f"<input type='text' name='{name}-note'></label></fieldset>"
    )
    return "".join(parts)


def main() -> None:
    parser = argparse.ArgumentParser()
    parser.add_argument("--pdf", type=Path, required=True)
    parser.add_argument("--out", type=Path, required=True)
    options = parser.parse_args()
    data = json.loads(QUESTIONS.read_text(encoding="utf-8"))
    measure = json.loads(MEASURE.read_text(encoding="utf-8"))["nouveaux-articles"][KEPT]
    rows = {row["id"]: row for row in measure["questions"]}
    body, count = [], 0
    for article in data["articles"]:
        passages = passages_of(article, options.pdf)
        body.append(f"<h2>{NAMES[article['id']]}</h2>")
        for question in data["questions"]:
            if question["article"] == article["id"]:
                judged = to_judge(question, rows[question["id"]], passages)
                body.append(_question(question, article, [passages[i] for i in judged]))
                count += len(judged)
    options.out.write_text(PAGE.format(body="\n".join(body), count=count), encoding="utf-8")
    print(f"{options.out}: {count} passages")


if __name__ == "__main__":
    main()
