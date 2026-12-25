"""Write the sheet on which a person validates the annotations of the pilot.

uv run python -m evaluation.feuille

One page without network and without dependency. The answers stay in the browser until the person
saves them in a file. They never replace the annotations by themselves.
"""

from __future__ import annotations

import json
from html import escape
from pathlib import Path

HERE = Path(__file__).parent
SHEET = HERE.parent / "docs" / "evaluation" / "feuille-de-validation.html"
FILES = {
    "Premier lot, déjà utilisé pour régler la recherche": "questions.json",
    "Second lot, utilisé une seule fois pour confirmer": "questions-confirmation.json",
}
NAMES = {"gcn": "GCN", "ppo": "PPO", "qlora": "QLoRA"}

PAGE = """<!doctype html>
<html lang="fr">
<meta charset="utf-8">
<meta name="viewport" content="width=device-width">
<title>Aplomb : valider les annotations du pilote</title>
<style>
  body {{ font: 1rem/1.5 system-ui, sans-serif; color: #10312f; background: #edf5f2;
         max-width: 46rem; margin: 0 auto; padding: 2rem 1rem 6rem; }}
  h1 {{ line-height: 1.2; }} h2 {{ margin-top: 3rem; }}
  fieldset {{ background: #fff; border: 1px solid #c9ddd7; border-radius: .5rem;
             margin: 1rem 0; padding: 1rem; }}
  legend {{ font-weight: 700; padding: 0 .4rem; }}
  .check {{ color: #b84e0e; }} li {{ margin: .3rem 0; }}
  label {{ display: inline-block; margin: .3rem 1rem .3rem 0; }}
  input[type=text] {{ width: 100%; box-sizing: border-box; padding: .4rem; font: inherit; }}
  footer {{ position: fixed; inset: auto 0 0; background: #0f4a46; color: #fff; padding: .8rem; }}
  button {{ font: inherit; padding: .4rem 1rem; }}
</style>
<h1>Valider les annotations du pilote</h1>
<p>Ces questions et ces annotations ont été écrites par des agents d’IA. Elles sont
<strong>provisoires</strong> tant que tu ne les as pas relues. Compte environ une heure.</p>
<ol>
  <li>Ouvre la page indiquée, puis cherche le passage qui commence par les mots cités.</li>
  <li>Le passage répond-il vraiment à la question ? Coche ta réponse.</li>
  <li>Si un meilleur passage existe, écris sa page et ses premiers mots.</li>
  <li>À la fin, enregistre le fichier. Tes réponses ne quittent pas ce navigateur.</li>
</ol>
<form>
{body}
</form>
<footer><button type="button">Enregistrer mes réponses</button> <span role="status"></span></footer>
<script>
  const form = document.querySelector("form");
  const state = document.querySelector("[role=status]");
  const key = "aplomb-validation";
  const fields = () => [...form.elements].filter((field) => field.name);
  const read = () => Object.fromEntries(new FormData(form));
  const count = () => {{
    const names = new Set(fields().filter((f) => f.type === "radio").map((f) => f.name));
    const done = Object.keys(read()).filter((name) => names.has(name)).length;
    state.textContent = `${{done}} questions sur ${{names.size}}`;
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
    link.download = "validation-aymen.json";
    link.click();
  }});
  count();
</script>
</html>
"""


def _question(question: dict, article: dict) -> str:
    one = escape(question["id"])
    places = "".join(
        f'<li><a href="https://arxiv.org/pdf/{article["arxiv"]}#page={place["page"]}" '
        f'target="_blank" rel="noreferrer">page {place["page"]}</a> : '
        f"« {escape(place['debut'])}… »</li>"
        for place in question["attendus"]
    )
    needed = "".join(f"<li>{escape(item)}</li>" for item in question["indispensables"])
    note = question.get("remarque", "")
    choices = [("oui", "D’accord"), ("partie", "En partie"), ("non", "Pas d’accord")]
    radios = "".join(
        f'<label><input type="radio" name="{one}" value="{value}"> {text}</label>'
        for value, text in choices
    )
    return (
        f"<fieldset><legend>{one}</legend>"
        f"<p><strong>{escape(question['question'])}</strong></p>"
        + (f"<p>Passages attendus :</p><ul>{places}</ul>" if places else "")
        + ("" if places else "<p>Annotée <strong>sans réponse dans l’article</strong>.</p>")
        + (f"<p>Une bonne réponse contient :</p><ul>{needed}</ul>" if needed else "")
        + (f'<p class="check">À vérifier : {escape(note)}</p>' if note else "")
        + f"{radios}<label style='display:block'>Commentaire ou meilleur passage"
        f'<input type="text" name="{one}-note"></label></fieldset>'
    )


def main() -> None:
    body = []
    for title, name in FILES.items():
        data = json.loads((HERE / name).read_text(encoding="utf-8"))
        body.append(f"<h2>{title}</h2>")
        for article in data["articles"]:
            body.append(f"<h3>{NAMES[article['id']]}, {article['arxiv']}</h3>")
            body += [
                _question(question, article)
                for question in data["questions"]
                if question["article"] == article["id"]
            ]
    SHEET.write_text(PAGE.format(body="\n".join(body)), encoding="utf-8")
    print(SHEET.relative_to(HERE.parent))


if __name__ == "__main__":
    main()
