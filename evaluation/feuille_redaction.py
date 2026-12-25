r"""Write the short sheet on which a person judges the written answers of the pilot.

uv run python -m evaluation.feuille_redaction --results FILE --judgements FILE --pdf DIR --out FILE

It holds extracts of the articles, so it stays on this machine: only this script is published. The
sheet never says what the author of the provisional judgements thought of a sentence.
"""

from __future__ import annotations

import argparse
import base64
import json
import random
from html import escape
from pathlib import Path

import pymupdf

from evaluation.feuille import NAMES
from evaluation.recherche import passages_of

SEED = 20261225
MOST = 24  # about 45 seconds each: less than 20 minutes
SCALE = 1.6

PAGE = """<!doctype html>
<html lang="fr">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>Aplomb : juger les phrases rédigées</title>
<style>
  body {{ font: 1rem/1.5 system-ui, sans-serif; color: #10312f; background: #edf5f2;
         max-width: 50rem; margin: 0 auto; padding: 2rem 1rem 6rem; }}
  h1 {{ line-height: 1.2; }}
  fieldset {{ background: #fff; border: 1px solid #c9ddd7; border-radius: .5rem;
             margin: 1.5rem 0; padding: 1rem; }}
  legend {{ font-weight: 700; padding: 0 .4rem; }}
  .said {{ font-size: 1.25rem; font-weight: 700; }}
  img {{ display: block; max-width: 100%; border: 1px solid #c9ddd7; }}
  label {{ display: inline-block; margin: .5rem 1rem .3rem 0; font-size: 1.1rem; }}
  input[type=text] {{ width: 100%; box-sizing: border-box; padding: .4rem; font: inherit; }}
  footer {{ position: fixed; inset: auto 0 0; background: #0f4a46; color: #fff; padding: .8rem; }}
  button {{ font: inherit; padding: .4rem 1rem; }}
</style>
<h1>Juger {count} phrases rédigées</h1>
<p>Compte 20 minutes au plus. Chaque phrase a été écrite par {model}, puis acceptée par les
contrôles d’Aplomb. Pour chacune, une seule question : <strong>l’extrait montré dit-il vraiment ce
que dit la phrase ?</strong></p>
<ul>
  <li><strong>Juste</strong> : l’extrait le dit, avec le bon modèle, la bonne mesure et la bonne
  condition.</li>
  <li><strong>Faux</strong> : l’extrait dit autre chose, ou ne le dit pas.</li>
  <li><strong>Je ne sais pas</strong> : tu hésites. C’est une vraie réponse.</li>
</ul>
<p>{origin} L’ordre est tiré au hasard. Les réponses restent dans ce navigateur jusqu’à ce que tu
les enregistres.</p>
<form>
{body}
</form>
<footer><button type="button">Enregistrer mes réponses</button> <span role="status"></span></footer>
<script>
  const form = document.querySelector("form");
  const state = document.querySelector("[role=status]");
  const key = "aplomb-redaction-{key}";
  const fields = () => [...form.elements].filter((field) => field.name);
  const read = () => Object.fromEntries(new FormData(form));
  const count = () => {{
    const names = new Set(fields().filter((f) => f.type === "radio").map((f) => f.name));
    const done = Object.keys(read()).filter((name) => names.has(name)).length;
    state.textContent = `${{done}} phrases sur ${{names.size}}`;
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
    link.download = "validation-redaction-aymen.json";
    link.click();
  }});
  count();
</script>
</html>
"""


def chosen(claims: list[dict], judgements: dict) -> tuple[list[dict], int, int]:
    """Every doubtful sentence, then others drawn at random. The draw can be done again."""
    doubtful = [one for one in claims if judgements[one["key"]]["avis"] != "juste"]
    others = [one for one in claims if judgements[one["key"]]["avis"] == "juste"]
    draw = random.Random(SEED)
    drawn = draw.sample(others, min(len(others), max(0, MOST - len(doubtful))))
    kept = doubtful + drawn
    draw.shuffle(kept)
    return kept, len(doubtful), len(others)


def extract(pdf: pymupdf.Document, place: dict, rects: list) -> str:
    """The passage as it is printed, with the figure that was found again."""
    page = pdf[place["page"] - 1]
    # The places are kept in the coordinates of the PDF, where the vertical axis goes up.
    to_page = page.transformation_matrix
    area = pymupdf.Rect()
    for line in place["rects"] + ([place["table"]["rect"]] if place["table"] else []):
        area |= pymupdf.Rect(line) * to_page
    area = (area + (-12, -12, 12, 12)) & page.rect
    for rect in rects:
        page.draw_rect(
            pymupdf.Rect(rect) * to_page + (-1, -1, 1, 1), color=(0.72, 0.3, 0.05), width=1
        )
    image = page.get_pixmap(matrix=pymupdf.Matrix(SCALE, SCALE), clip=area).tobytes("png")
    return f'<img alt="" src="data:image/png;base64,{base64.b64encode(image).decode()}">'


def main() -> None:
    parser = argparse.ArgumentParser()
    for name in ("results", "judgements", "pdf", "out"):
        parser.add_argument(f"--{name}", type=Path, required=True)
    options = parser.parse_args()
    results = json.loads(options.results.read_text(encoding="utf-8"))
    judgements = json.loads(options.judgements.read_text(encoding="utf-8"))["phrases"]
    questions = json.loads((Path(__file__).parent / "questions.json").read_text(encoding="utf-8"))
    owner = {one["id"]: one["article"] for one in questions["questions"]}
    claims = [
        {**claim, "key": f"{one['id']}/{rank}", "question": one["question"], "id": one["id"]}
        for one in results["resultats"]
        for rank, claim in enumerate(one.get("reponse", {}).get("claims", []), 1)
        if claim["sentence"]
    ]
    kept, doubtful, others = chosen(claims, judgements)
    articles = {article["id"]: article for article in questions["articles"]}
    passages = {name: passages_of(article, options.pdf) for name, article in articles.items()}
    body = []
    for number, claim in enumerate(kept, 1):
        article = articles[owner[claim["id"]]]
        places = [(claim["passage_id"], claim["rects"])]
        if claim["other"]:
            places.append((claim["other"]["passage_id"], claim["other"]["rects"]))
        shown = []
        for index, rects in places:
            place = passages[article["id"]][index]
            with pymupdf.open(options.pdf / f"{article['sha256']}.pdf") as pdf:
                picture = extract(pdf, place, rects)
            link = f"https://arxiv.org/pdf/{article['arxiv']}#page={place['page']}"
            shown.append(
                f'<p>{NAMES[article["id"]]}, <a href="{link}" target="_blank" rel="noreferrer">'
                f"page {place['page']}</a></p>{picture}"
            )
        two = (
            "<p>Aplomb dit que ces deux valeurs concernent le même modèle, la même mesure et la "
            "même condition. Est-ce juste ?</p>"
            if claim["other"]
            else ""
        )
        radios = "".join(
            f'<label><input type="radio" name="{claim["key"]}" value="{value}"> {text}</label>'
            for value, text in (("juste", "Juste"), ("faux", "Faux"), ("?", "Je ne sais pas"))
        )
        body.append(
            f"<fieldset><legend>{number} sur {len(kept)}</legend>"
            f"<p>Question posée : {escape(claim['question'])}</p>"
            f'<p class="said">« {escape(claim["sentence"])} »</p>{"".join(shown)}{two}{radios}'
            f'<input type="text" name="{claim["key"]}-note" aria-label="Commentaire" '
            'placeholder="Commentaire, si tu veux"></fieldset>'
        )
    origin = (
        f"Ce sont toutes les phrases affichées pendant l’essai. {doubtful} posent question."
        if len(kept) == len(claims)
        else f"Sur {len(claims)} phrases affichées, la feuille reprend les {doubtful} cas jugés "
        f"faux ou douteux et {len(kept) - doubtful} autres, tirés au hasard parmi {others}."
    )
    options.out.parent.mkdir(parents=True, exist_ok=True)
    options.out.write_text(
        PAGE.format(
            count=len(kept),
            model=escape(results["modele"]),
            origin=origin,
            key=SEED,
            body="\n".join(body),
        ),
        encoding="utf-8",
    )
    print(options.out, len(kept), "phrases,", doubtful, "douteuses")


if __name__ == "__main__":
    main()
