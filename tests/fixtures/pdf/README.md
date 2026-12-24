# PDF de test

`fixture.pdf` est un article fictif de 3 pages, écrit pour Aplomb. Ses modèles, son corpus, ses références et ses chiffres sont inventés : ce ne sont pas des mesures.

| Fichier | Rôle |
|---|---|
| `fixture.tex` | Source du PDF |
| `fixture.pdf` | PDF versionné, utilisé par les tests |
| `expected.json` | Page, occurrence et texte attendus de chaque cas |

## Lire `expected.json`

- `page` commence à 1. `occurrence` commence à 1 sur cette page, dans l'ordre d'extraction de PyMuPDF.
- `occurrences_by_page` compte toutes les apparitions du texte, page par page.
- `raw_text` est le texte brut extrait, avec ses ligatures, ses retours à la ligne et son exposant perdu.
- `normalized_text` est le même texte après la normalisation de l'[ADR 0001](../../../docs/adr/0001-separer-position-et-soutien.md). Il sert seulement à comparer.
- `restored_text` est le texte restitué de l'exposant.

## Le piège du tableau

Le tableau reproduit le cas ByteNet. MarlNet (27.35) et Quillon (base) (27.53) sont sur deux lignes voisines, dans la même colonne, avec les mêmes chiffres dans un autre ordre. Les autres cellules de MarlNet sont vides, et 27.53 apparaît aussi dans le texte.

## Reconstruire

```bash
make fixture-pdf
```

La commande demande Docker et utilise une image TeX Live figée. La même source redonne le même fichier, octet pour octet. Après une modification, mettre à jour `expected.json` à la main, puis lancer :

```bash
uv run pytest tests/test_pdf_fixture.py
```

## Polices

Toutes les polices sont des Latin Modern incorporées, sous [GUST Font License](https://www.gust.org.pl/projects/e-foundry/licenses), librement redistribuables.
