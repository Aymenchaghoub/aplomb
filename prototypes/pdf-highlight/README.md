# PROTOTYPE JETABLE : surligner une phrase dans le PDF

Issue [#9](https://github.com/Aymenchaghoub/arxiv-rag-research-assistant/issues/9). Branche `proto/pdf-highlight`, jamais fusionnée. Aucun import depuis ou vers l'application : seul le PDF de test est lu.

**Question :** peut-on surligner exactement, dans PDF.js, un passage localisé par PyMuPDF ?

## Lancer

Depuis la racine du dépôt, avec Node 22.13 ou plus et `uv` :

```bash
npm --prefix prototypes/pdf-highlight start
```

## Chemin d'une position

1. `extract.py` lit les caractères avec PyMuPDF, retient ceux du passage et fusionne leurs boîtes, une par ligne. Ici, le passage est repéré dans le texte extrait par la page et le numéro d'exemplaire de `expected.json`.
2. Il convertit ces boîtes en coordonnées PDF avec l'inverse de `Page.transformation_matrix`.
3. La page convertit les deux coins avec `PageViewport.convertToViewportPoint`. `convertToViewportRectangle` n'existe plus dans PDF.js 6.
4. La page compare l'empreinte SHA-256 du PDF, relit le texte de la zone avec PDF.js et le compare au passage, après la normalisation de l'ADR 0001. Le surlignage n'apparaît que si les deux contrôles passent.

Aucun décalage n'est ajusté à la main.

**Condition indispensable :** `extract.py` active l'option `set_small_glyph_heights` de PyMuPDF. Par défaut, les boîtes font 14,1 pt de haut pour un interligne de 11,96 pt : elles débordent sur les lignes voisines, et 19 configurations sur 20 échouent.

## Mesure, fixée avant le premier relevé

**Vérité de référence, sans PyMuPDF.** `make_witnesses.py` copie le PDF de test en ajoutant deux ordres de couleur dans le contenu de la page, pour que le passage soit dessiné en blanc. L'encre qui disparaît à l'affichage dans PDF.js est donc exactement celle du passage. Effacer ne peut qu'éclaircir la page : le témoin est rejeté si un seul pixel est plus sombre que dans l'original, signe qu'une lettre a bougé.

> Deux témoins ont été écartés par ce contrôle avant tout relevé. Une recompilation LaTeX avec le passage en rouge déplaçait un peu les lettres, car `xcolor` découpe les lignes et pdfTeX arrondit alors autrement. Un passage rouge dans le PDF original se confondait avec le lissage coloré des polices. Pour la même raison, l'encre se juge désormais sur le canal le plus sombre. Ces choix datent d'après le premier commit de cette méthode, mais d'avant la lecture du moindre écart. Le tableau de tolérance, lui, n'a pas changé depuis ce commit.

**Mesure.** `measure.ts` compare des captures réelles du navigateur : l'encre du passage d'un côté, le fond vert d'eau de l'autre. Un pixel compte comme de l'encre à partir de 64 niveaux sur 255, sur le canal le plus sombre. « px » désigne un pixel d'écran, « pt » un point PDF.

**Configurations.** Zooms 100 % et 160 %, densités 1 et 2, soit 4 par cas. 160 % donne une page de 979,2 × 1267,2 px, ce qui met les arrondis à l'épreuve.

**Tolérance, pour chaque ligne :**

| Contrôle | Limite | Raison |
|---|---|---|
| Encre du passage hors du surlignage | 1 px au plus de chaque côté | Arrondi à la grille de l'écran |
| Encre voisine sous le surlignage | 0 pixel | Rien d'autre ne doit être surligné |
| Marge à gauche et à droite | 1 pt + 1 px au plus | Moins que la lettre la plus étroite, « i », 2,77 pt |
| Marge en haut et en bas | 3 pt + 1 px au plus | Un quart de l'interligne, 11,96 pt |

Une seule valeur hors limite fait échouer le cas. Cinq positions volontairement fausses vérifient que l'erreur est vue, par la page ou par la mesure.

**Limites de la mesure :** un décalage de 1 pt peut passer inaperçu. Les décalages de 3 pt essayés, à droite, en haut et en bas, sont tous vus. Seul le fond est mesuré. Le contour pointillé, dessiné à l'extérieur, peut toucher la ponctuation qui suit.

La mesure demande le Chromium de Playwright, à installer une fois avec `npx playwright install chromium` depuis ce dossier.

```bash
npm --prefix prototypes/pdf-highlight run measure
```

Pour reconstruire les témoins :

```bash
npm --prefix prototypes/pdf-highlight run witnesses
```
