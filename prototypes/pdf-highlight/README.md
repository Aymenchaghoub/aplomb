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

# Suite : cellules et exposants

Issue [#10](https://github.com/Aymenchaghoub/arxiv-rag-research-assistant/issues/10), même branche jetable.

**Question :** les tableaux et les exposants sont-ils assez fiables pour être surlignés ?

**Règle principale :** un résultat « incertain » est acceptable, un mauvais surlignage présenté comme sûr ne l'est jamais.

## Critères, fixés avant l'extraction

**Valeurs attendues.** Elles ont été lues à l'œil sur l'image des pages, sans extraire le texte.

- PDF de test : `annotations/fixture.json`, 17 valeurs et 3 cases vides.
- *Attention Is All You Need*, `1706.03762v7`, tableau 2 : 31 valeurs et 7 cases vides, trois phrases, un exposant et deux appels de note numériques. Ni l'article ni l'annotation ne sont versionnés. Empreinte SHA-256 de l'annotation : `49a681c4502a570233eb1f41e469d8d84867498bd87d89cd9a26304d2ab39f3d`.

**Verdict d'une cellule**

| Verdict | Définition |
|---|---|
| Exacte | Présentée comme fiable, avec la valeur, l'exposant, la ligne, la colonne et le groupe annotés, et un surlignage dans la tolérance aux deux zooms et aux deux densités |
| Incertaine | Avertissement, aucun surlignage |
| Fausse | Présentée comme fiable alors qu'un seul de ces éléments est faux ou hors tolérance |

- Une case vide est exacte si elle est annoncée vide, fausse si elle reçoit une valeur. Une valeur annoncée vide est fausse.
- Les deux coûts du Transformer sont centrés sous EN-DE et EN-FR à la fois. Aucune des deux colonnes n'est la bonne : le verdict attendu est « incertaine », et en choisir une est faux.
- La valeur affichée est comparée après la normalisation de l'ADR 0001. Seuls les espaces autour de « · » et « × » sont ignorés, car ce sont des blancs de composition.
- La tolérance de surlignage est celle du tableau ci-dessus, sans changement. Les filets du tableau comptent comme de l'encre voisine.

**Exposants.** Un nombre est restitué en puissance si le petit chiffre est plus petit, plus haut et collé à un nombre entier, lui-même précédé de « × », « · » ou « = ». Un petit chiffre qui porte un lien n'est jamais un exposant. Tout autre petit caractère surélevé ou abaissé rend la position incertaine, sans rien transformer. Le texte brut est toujours gardé.

**Recommandation**

| Résultat | Recommandation |
|---|---|
| Au moins une cellule ou un exposant faux | Revoir la localisation |
| Aucun faux, et au moins 90 % des valeurs à colonne unique exactes dans chaque PDF | Continuer |
| Aucun faux, mais moins de 90 % | Continuer avec avertissement |

L'extracteur est mis au point sur le PDF de test seul, puis lancé sur l'article. Tout changement fait après ce premier lancement est signalé.

## Résultats

| PDF | Cellules | Exactes | Incertaines | Fausses |
|---|---|---|---|---|
| PDF de test, tableau 1 | 20 | 20 | 0 | 0 |
| *Attention*, tableau 2, premier lancement | 38 | 31 | 2 | **5** |
| *Attention*, tableau 2, après correction | 38 | 31 | 7 | 0 |

Une case vide compte comme une cellule. Sur *Attention*, 24 des 29 valeurs à colonne unique sont exactes, soit 83 %. **Recommandation : continuer avec avertissement.**

**Ce qui a changé après le premier lancement sur l'article.** Les cinq cellules fausses avaient la bonne valeur, la bonne ligne et la bonne colonne, mais leur fond recouvrait le filet voisin.

1. Arrêter la zone au filet n'a pas suffi : navigateur et filet partagent encore une rangée de pixels. Cet essai a été retiré.
2. Une zone qui touche un filet rend désormais la cellule incertaine.
3. À la relecture, un second tableau de même largeur sur la page prêtait ses lignes au premier. Une autre légende entre les filets rend maintenant tout le tableau incertain. Aucune position mesurée n'a changé.

**Ce qui a changé avant, sur le PDF de test.** La boîte du signe « · » descend jusqu'à la ligne suivante. La hauteur d'une zone vient donc des lettres et des chiffres seuls.

**Ce qui a changé dans l'instrument**, sans toucher à la tolérance. Le fond est aussi reconnu sous les bords lissés des lettres, car un nombre court peut couvrir toute une rangée de pixels. Pour la phrase de deux lignes de l'article, un témoin par ligne sépare des encres qui se touchent.

**Limites**

- Deux tableaux mesurés, de même forme : filets horizontaux, une ligne par modèle, au plus deux niveaux d'en-tête.
- La page relit la valeur et ses intitulés, mais ne voit pas une zone trop haute ou décalée vers le bas. Seule la mesure l'a vue.
- Un en-tête coupé par un filet pleine largeur serait lu comme une ligne de données. Une ligne coupée en deux donnerait de fausses cases vides. Ces deux cas ne sont pas traités.
- Un appel de note sans lien, collé à un nombre qui suit « = », « × » ou « · », serait pris pour un exposant.
- Les cellules n'ont été mesurées que dans Chromium.

## Lancer les mesures

Pour ajouter l'article, placer `1706.03762v7` dans `local/attention.pdf`, puis relancer le prototype. Son tableau 2 apparaît dans la page. Les phrases et la mesure demandent aussi l'annotation locale `local/annotations/attention.json`. Le dossier `local/` est ignoré par Git.

```bash
npm --prefix prototypes/pdf-highlight run measure:cells
```

Les cas de #9 dans le Firefox installé, `/usr/lib64/firefox/firefox` ou le chemin donné par `FIREFOX` :

```bash
npm --prefix prototypes/pdf-highlight run measure:firefox
```
