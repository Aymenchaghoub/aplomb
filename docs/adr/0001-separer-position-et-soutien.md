# Contrôler séparément la position d'un passage et son soutien

Statut : accepté, 24 décembre 2026. Complété le même jour avec les résultats du [prototype de surlignage](../cadrage-v1.md#résultats-de-létape-2). Précisé le 25 décembre 2026 : la structure d'un tableau et la position du surlignage sont deux contrôles distincts.

Un passage bien surligné peut ne pas justifier la phrase qui le cite : pendant l'audit, un modèle a attribué au Transformer le score de ByteNet, pourtant bien présent dans le texte. Aplomb fait donc deux contrôles distincts, jamais fusionnés en un score. La **position fiable** dit où se trouve le texte. Le **soutien** dit s'il justifie l'affirmation.

## Position fiable

Tous ces contrôles doivent passer. Aucun seuil de score.

1. L'empreinte du PDF affiché est celle du PDF importé.
2. La position vient de l'extraction, jamais d'une recherche de texte après coup. « 28.4 » apparaît trois fois dans *Attention Is All You Need*. Pour un texte répété, seule cette position identifie le bon exemplaire.
3. Le texte relu dans la zone surlignée est égal au passage, après la normalisation ci-dessous.
4. Pour une cellule de tableau, la structure est aussi reconnue et la zone ne touche aucun filet, selon la section « Cellules de tableau ».

Sinon la position est incertaine : la page s'ouvre avec un avertissement, sans surlignage.

Le contrôle 3 ne remplace pas le contrôle 2. Avec le mauvais exemplaire d'un texte répété, le texte relu est identique : la page du prototype l'a accepté.

## Hauteur des zones

L'extraction active toujours `set_small_glyph_heights` dans PyMuPDF, pour utiliser la hauteur réelle des glyphes. Par défaut, les boîtes du PDF de test font 14,1 pt de haut pour un interligne de 11,96 pt : elles débordent sur les lignes voisines. Sans cette option, 19 configurations sur 20 échouent dans le prototype.

## Cellules de tableau

Une cellule est **incertaine par défaut**. Deux questions se posent séparément :

- **La structure est-elle reconnue ?** Oui seulement si la ligne, la colonne et le groupe d'en-têtes, s'il y en a un, sont retrouvés sans ambiguïté. Sinon elle est ambiguë.
- **Le surlignage est-il fiable ?** Oui seulement si la structure est reconnue et si tous les contrôles de position passent.

Une structure ambiguë rend donc toujours la position incertaine. L'inverse est faux : une position incertaine ne dit rien contre la structure.

| Cas | Structure | Position | Raison |
|---|---|---|---|
| Zone qui touche un filet du tableau | Reconnue | Incertaine | Le surlignage recouvrirait le filet |
| Valeur centrée sous plusieurs colonnes | Ambiguë | Incertaine | Aucune des colonnes n'est la bonne |
| En-tête coupé par un filet pleine largeur | Ambiguë | Incertaine | Le bas de l'en-tête serait lu comme une ligne de données |
| Ligne du tableau coupée en deux | Ambiguë | Incertaine | Elle donnerait de fausses cases vides |

Le prototype ne détectait pas les deux derniers cas, ni l'appel de note sans lien collé à un nombre, décrit plus bas. L'import les signale depuis l'étape 3, et chacun a son test.

La lecture de vrais articles a ajouté quatre règles :

- Une légende entre deux tableaux ne dit pas lequel est le sien. La structure est ambiguë. Certains articles placent la légende sous le tableau : prendre le plus proche donnait les valeurs du tableau voisin.
- Une première case d'en-tête vide désigne la colonne des intitulés de ligne. Sans cette règle, une valeur devenait l'intitulé.
- Un tableau qui n'a qu'un filet sous son en-tête est lu s'il suit sa légende et si chaque ligne tient dans la largeur du filet, jusqu'à un vide net.
- Un en-tête sur plusieurs lignes superposées et deux lignes de même intitulé restent ambigus.

L'[ADR 0004](0004-controler-les-affirmations-par-type.md) dit ce que chaque incertitude change pour un chiffre rédigé.

## Normalisation avant comparaison

| Élément | Règle |
|---|---|
| Unicode | Forme NFC. Pas NFKC, qui change un exposant en chiffre ordinaire : 10² deviendrait 102. |
| Ligatures | Table explicite : ﬁ, ﬂ, ﬀ, ﬃ, ﬄ. |
| Espaces | Toute suite d'espaces ou de retours à la ligne devient un espace. |
| Césure de fin de ligne | Le trait d'union suivi d'un retour à la ligne est ignoré des deux côtés, uniquement entre deux lettres. |
| Chiffres, signes, unités | Aucune tolérance. |

La normalisation sert uniquement à comparer.

## Exposants et indices

La couche texte d'un PDF peut perdre un exposant : page 8 d'*Attention Is All You Need*, 10¹⁸ est extrait « 1018 ». Relire le même texte ne détecte pas cette erreur.

- Chaque passage garde deux textes : le **texte brut** extrait, jamais modifié, et le **texte restitué** affiché.
- Un nombre n'est restitué en puissance (« 10^18 ») que si la taille et la hauteur des caractères le montrent et que le contexte est clairement mathématique.
- Un appel de note ou tout cas ambigu n'est pas transformé. La position **du chiffre** devient incertaine et sa **lecture est douteuse** : on ne sait pas quels caractères appartiennent au nombre. Le reste du paragraphe garde sa position.
- Un appel de note sans lien, collé à un nombre, est un cas ambigu. Après « = », « × » ou « · », le prototype le prendrait pour un exposant.

## Considered Options

- **Seuil de similarité** : rejeté. Il accepterait 23,75 pour 28,4 dans un long passage par ailleurs identique.
- **Recherche du texte dans le PDF au moment de l'affichage** : rejetée, elle confond les occurrences répétées.

## Consequences

- Les tableaux donneront souvent une position incertaine si leur structure n'est pas retrouvée. C'est voulu.
- Le contrôle du soutien est décrit dans l'ADR 0004.

## Deuxième relecture, dans le navigateur

L'extraction (PyMuPDF) et l'affichage (PDF.js) sont deux lecteurs différents. Avant d'entourer un passage, l'interface relit la zone avec PDF.js, caractère par caractère, sur la page affichée. Les lettres et les chiffres doivent être les mêmes, dans le même ordre. Seuls de petits caractères (exposants, indices) peuvent dépasser un peu de la zone. Sinon, l'interface écrit « Position incertaine » et n'entoure rien.

Mesure sur quatre articles réels (1706.03762v7, 1609.02907v4, 1707.06347v2, 2305.14314v1) : sur 611 passages dont la position était sûre à l'import, 609 sont confirmés. Les 2 refusés contiennent des formules. Les mêmes zones descendues d'une ligne environ sont toutes refusées.
