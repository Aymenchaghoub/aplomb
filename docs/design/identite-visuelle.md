# Aplomb : identité visuelle

Référence pour l'interface, complétée par les [règles V2](REGLES-V2.md).
Statut : nom et direction validés par Aymen le 24 décembre 2026. Alignée sur les règles V2 le 25 décembre 2026 : couleurs, deux polices, bibliothèque, provenance, fil et rail.
En cas d'écart, les règles V2 l'emportent sur ce document, et ce document sur les maquettes. Le vocabulaire est défini dans `GLOSSARY.md`.

## Idée

Un fil à plomb vérifie qu'un mur est droit. Aplomb vérifie qu'une phrase tient.
Chaque affirmation est reliée par un fil au passage de l'article qui la soutient.

Public : étudiants qui lisent un article de ML hors de leur spécialité.
Interface, questions et réponses en français. Articles et citations en anglais, jamais traduits en silence.

## Signification du plomb

| État | Fil | Plomb | Page |
|---|---|---|---|
| Passage proche | Aucun | Aucun | Page à plat, fond vert d'eau et trait vert dans la marge |
| Endroit choisi dans « Où est ce chiffre ? » | Orange, continu | Plein, à la hauteur du chiffre | Page à plat, chiffre en orange plein. Aplomb ne dit pas si ce nombre est juste |
| Chiffre retrouvé | Orange, continu | Plein, posé sur le passage | La bonne page sort de la pile |
| À vérifier dans le passage | Orange, tireté | Plein, posé sur le passage | La bonne page sort de la pile |
| Preuve non trouvée | Blanc, continu | Vide, suspendu | Aucune page ne sort |
| Affirmation retirée | Aucun | Aucun | Aucune page ne sort. Un bouton ouvre le passage cité en vert d'eau |
| Chiffre non contrôlé | Aucun | Aucun | Aucune page ne sort. Un bouton ouvre la page avec l'avertissement, sans surlignage |
| Toutes les affirmations retirées | Aucun | Aucun | Page à plat, message de retrait, passages proches en vert d'eau |
| Panne de rédaction | Aucun | Aucun | Page à plat, passages proches en vert d'eau |
| Import | Orange, continu | Descend avec les pages lues | Pile en construction |

Règles :

- Sans affirmation rédigée, il n'y a pas de preuve : seulement des passages proches, sans orange ni plomb. « Où est ce chiffre ? » utilise le fil pour montrer un endroit, jamais pour prouver.
- Le plomb touche une page uniquement si la position du passage est vérifiée.
- Position incertaine : ouvrir la page avec un avertissement, sans surlignage ni plomb posé. Un chiffre de tableau garde son statut « retrouvé » si la structure du tableau est reconnue et si sa lecture n'est pas douteuse.
- Preuve partielle : un état par affirmation, jamais un état global optimiste.
- Deux valeurs dans l'article : montrer les deux passages sans choisir, avec le statut « Deux valeurs dans l'article ». Il exige que les deux passages soient retrouvés et portent sur le même modèle, la même mesure et la même condition. Aplomb ne promet pas de détecter toutes les divergences. Exemple réel : 41,8 et 41,0 BLEU en anglais-français dans *Attention Is All You Need*, tableau 2 et section 6.1.
- « Non trouvée » ne signifie ni nul, ni faux. Cet état vient uniquement d'une abstention déclarée par la rédaction.
- « Retirée » signifie qu'un contrôle d'Aplomb a échoué. Ce n'est jamais une absence de preuve dans l'article.
- « Non contrôlé » signifie qu'Aplomb n'a pas pu contrôler le chiffre, car la structure du tableau est ambiguë ou la lecture du chiffre est douteuse. Ce n'est ni un retrait, ni une preuve non trouvée.
- Le plomb posé garantit l'emplacement du passage. Aplomb n'écrit jamais « vérifié » ni « étayé » à propos d'une affirmation.
- Retrouver un chiffre dans une phrase ne prouve pas qu'il est attribué au bon modèle ou à la bonne condition.

## Passages proches, avant la réponse rédigée

La lecture sans rédaction (étape 4) montre les passages renvoyés par la recherche, sans dire qu'ils répondent.

- Titre : « Passages les plus proches ».
- Mention toujours visible : « Ils ne répondent peut-être pas à ta question ».
- Extrait anglais et page. Aucune référence numérotée `[1]`, réservée aux preuves.
- Fond vert d'eau et trait vert dans la marge. La preuve a en plus un fil et, le plus souvent, un chiffre encadré : la forme les distingue sans la couleur.
- « Aucun passage trouvé » apparaît uniquement si la recherche ne renvoie rien.
- « Preuve non trouvée » n'apparaît jamais à cette étape.

« Chercher » n'affiche que cette liste. « Rédiger une réponse » est une action séparée, visible seulement si un modèle est disponible.

En cas de panne, afficher « Le modèle de rédaction ne répond pas », puis cette même liste. Une sortie invalide est aussi une panne : « La rédaction n'a pas fourni de réponse exploitable ».

## Fiche d'identité de l'article

- Titre, auteurs, version lue et sa date, autres versions, retrait éventuel, commentaire des auteurs cité tel quel.
- Source et date de consultation toujours visibles. Actualisation seulement à la demande.
- Une information absente s'affiche « non vérifié », jamais « aucun problème ».
- Mention permanente : « arXiv diffuse des prépublications. Y figurer ne prouve pas une relecture par des pairs. » Source : [arXiv](https://info.arxiv.org/about/index.html).
- Aucun jugement de fiabilité, aucun score. Ni orange, ni plomb.

## Repères de lecture

« Par où commencer ? » propose six questions fixes. En choisir une la place dans le champ et montre des sections où lire, d'après les titres de l'article. Ce sont des endroits, pas des réponses. Si aucun titre ne convient, Aplomb le dit et lance la recherche habituelle. Le texte reste modifiable, et chaque question peut être envoyée seule à la recherche : elle doit donc se comprendre sans les autres :

1. Quel problème l'article veut-il résoudre ?
2. Quelle méthode les auteurs proposent-ils ?
3. Sur quelles données la méthode est-elle testée ?
4. Comment les auteurs mesurent-ils les performances de la méthode ?
5. Quels résultats la méthode obtient-elle, et par rapport à quelles autres méthodes ?
6. Quelles limites les auteurs reconnaissent-ils ?

Pour aller plus loin sur la lecture par étapes : Keshav, [How to Read a Paper](https://doi.org/10.1145/1273445.1273458), 2007.

## Copier la référence

Le bouton copie l'extrait anglais exact, sa page et la référence au format [APA des prépublications](https://apastyle.apa.org/style-grammar-guidelines/references/examples/preprint-article-references). L'année est celle de la version lue. L'adresse contient la version lue, par exemple `https://arxiv.org/abs/1609.02907v4`, car le DOI arXiv mène toujours à la dernière version ([arXiv](https://info.arxiv.org/help/doi.html)). Si la position est incertaine, la page est copiée avec la mention « à vérifier ».

## Cinq blocs à ne jamais confondre

Ils apparaissent avec la réponse rédigée (étape 6). L'aide de lecture peut apparaître avant.

1. **Preuve** : orange, référence numérotée `[1]`, extrait anglais, page. Un chiffre de tableau s'affiche avec sa ligne, sa colonne et son groupe d'en-têtes, et la mention « unité non précisée » si le tableau n'en donne aucune. Si la rédaction a oublié l'unité, celle du tableau s'affiche avec la mention « unité lue dans le tableau ». Chaque affirmation porte un des statuts décrits plus bas. L'affirmation choisie affiche sa provenance en texte : ligne, mesure, condition, tableau ou section, page. Une information inconnue est omise, jamais inventée.
2. **Preuve non trouvée** : contour vide, référence `[ ]`, texte explicite. Elle apparaît seulement si la rédaction déclare que les passages fournis ne répondent pas. Elle ne porte pas sur tout l'article.
3. **Affirmation retirée** : ligne neutre sans référence ni contour, texte « Une affirmation a été retirée : elle ne correspondait pas au passage cité. » Le bouton « Voir le passage » l'ouvre en vert d'eau. La valeur retirée n'est jamais affichée. Ni orange, ni plomb.
4. **Chiffre non contrôlé** : ligne neutre sans référence ni contour, texte « Un chiffre n'a pas pu être contrôlé : lis-le directement dans le tableau. » Si le chiffre est dans une phrase, la fin devient « dans le passage ». Le bouton « Ouvrir la page » l'ouvre avec l'avertissement, sans surlignage. Le chiffre rédigé n'est jamais affiché. Ni orange, ni plomb.
5. **Aide de lecture** : panneau séparé et repliable, sans orange ni référence. Mention « Explication d'Aplomb, absente de l'article ».

Le libellé et la forme suffisent à les distinguer sans la couleur.

## Statut d'une affirmation

Proposition visuelle, à valider sur une vraie page.

| | Chiffre retrouvé | À vérifier |
|---|---|---|
| Libellé | « Chiffre retrouvé dans le tableau », avec ligne, colonne et groupe, ou « Chiffre retrouvé dans le passage » | « À vérifier dans le passage » |
| Étiquette | Fond plein, pictogramme d'un chiffre encadré | Contour tireté sans fond, pictogramme d'un œil |
| Fil | Continu | Tireté |
| Dans la page | Passage très clair, chiffre en orange plein et encadré | Passage très clair, rien en orange plein |

- Pas de coche ni de vert : ils feraient croire que l'affirmation est validée.
- Sous « Chiffre retrouvé dans le passage », toujours afficher : « Vérifie à quel modèle et à quelle condition il se rapporte. »
- Le plomb est identique dans les deux cas : il garantit seulement l'emplacement.
- Si la position est incertaine, rien n'est surligné ni encadré dans la page, quel que soit le statut.
- « À vérifier » ne sert jamais pour un chiffre de tableau que l'on n'a pas pu contrôler.
- « Deux valeurs dans l'article » a la même forme qu'un chiffre retrouvé, avec un pictogramme de deux chiffres. Les deux passages sont proposés l'un à côté de l'autre.
- Les affirmations non confirmées, retirées ou non contrôlées, sont dans une liste repliée. L'ouvrir ne change ni l'affirmation choisie, ni la page, ni la position de lecture.

## Couleurs

| Jeton | Valeur | Usage |
|---|---|---|
| `--fond` | `#0F4A46` | Fond principal |
| `--plan` | `#1D6B64` | Passage, panneaux |
| `--preuve` | `#FFB37A` | Chiffre retrouvé, statut, action principale |
| `--preuve-pale` | `#FFF0E4` | Fond du passage d'une preuve, trait `--fil-clair` dans la marge |
| `--fil` | `#FF8F45` | Fil sur fond sombre |
| `--fil-clair` | `#B84E0E` | Fil sur fond clair |
| `--proche` | `#DDF1EB` | Fond d'un passage proche, trait `--plan` dans la marge |
| `--page` | `#FFFFFF` | Page de l'article |
| `--table` | `#C9DDD7` | Fond autour de la page à plat |
| `--encre` | `#10312F` | Texte sur clair et sur orange |
| `--texte-doux` | `#D5E8E3` | Texte secondaire sur fond sombre |
| `--voile` | `#EDF5F2` | Panneaux clairs de la lecture |
| `--texte-second` | `#47645F` | Texte secondaire sur fond clair |

Contrastes calculés : blanc sur fond 10,1:1, orange sur fond 5,7:1, blanc sur plan 6,3:1, encre sur orange 8,0:1, encre sur proche 11,9:1, contour plan sur page 6,3:1, texte second sur voile 5,8:1 et sur table 4,6:1, texte doux sur plan 4,9:1, fil clair sur page 5,1:1.
Le fond `--proche` seul se voit peu sur la page blanche (1,2:1), et `--preuve-pale` aussi : le trait dans la marge est obligatoire.
Interdit : texte orange `#FFB37A` sur blanc (1,8:1).

L'orange signale la preuve ou l'action principale. Il ne sert pas de décoration.

## Typographie

- **Literata** : titres, questions, affirmations.
- **Familjen Grotesk** : commandes, explications, statuts.

Graisses 400, 500 et 700. Les deux polices sont hébergées localement : l'app doit marcher hors ligne.
Titre d'accueil 76 px, question 38 px (30 px à plat), affirmation 18 à 19 px, texte 16 px minimum.

## Écrans

| Écran | Rôle |
|---|---|
| Accueil | Coller un lien ou un identifiant arXiv, reprendre la dernière lecture. Dessin : une pile de feuilles et le plomb à côté d'une case |
| Bibliothèque | Une pile d'articles vue par la tranche : compacte, un peu plus épaisse quand l'article a plus de pages, marque-page à l'avancement de la lecture. Import toujours visible. Recherche, tri, suppression confirmée |
| Page à plat | Vue par défaut. Lire et vérifier dans le vrai PDF |
| Lecture en volume | À partir de l'étape 6, sur demande. Comprendre d'où vient une affirmation |
| Import et erreurs | Lecture en cours avec annulation, mauvais article, article déjà présent, PDF sans texte, arXiv qui ne répond pas, encodeur absent |
| Téléphone | Deux onglets, « Questions » et « Article ». Un passage choisi s'ouvre à une taille lisible |

La page à plat s'ouvre toujours en premier. Le volume s'ouvre avec « Déplier la preuve » : il relie Réponse, Passage et Page, donc il n'existe qu'avec une réponse rédigée. Toute preuve doit être accessible sans la 3D.

## Mouvement

- Le fil part de l'élément choisi, suit la règle graduée au-dessus du PDF, puis descend jusqu'au plomb. Le chemin exact est dans les [règles V2](REGLES-V2.md#fil-et-rail-étape-6).
- Le tracé dure environ 0,6 s et peut être interrompu. Le fil s'atténue ensuite. L'affirmation et le chiffre restent bien visibles.
- Déplier la preuve : 0,6 s, piloté par l'utilisateur.
- Accueil : le plomb oscille une seule fois, une seconde, puis s'arrête.
- Aucun mouvement en boucle.
- `prefers-reduced-motion` : afficher directement l'état final.

## Contraintes techniques

- Plans 3D en CSS dessinés dans un ordre fixe, du plus bas au plus haut. Ne pas utiliser `preserve-3d` avec un fil qui traverse les plans : la maquette a montré des plans découpés dans Chrome.
- Clavier complet, focus visible, cibles de 44 px minimum.
- Remercier arXiv dans l'app : « Thank you to arXiv for use of its open access interoperability. » Ne pas mettre « arXiv » dans le nom du produit.

## À valider

- Nom du paquet et du dépôt : `aplomb` est déjà pris sur npm et PyPI.
