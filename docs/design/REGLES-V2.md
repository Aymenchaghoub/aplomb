# Règles V2 de l'interface

Statut : fixées par Aymen le 25 décembre 2026. Elles l'emportent sur les ADR, la spec et les anciennes maquettes, sauf pour la sécurité et l'honnêteté des preuves, qui passent toujours en premier.

Les données d'articles visibles sur les maquettes sont des exemples non vérifiés. Elles ne sont reprises ni dans le code, ni dans les tests, ni dans la documentation.

## Identité

- **Literata** : titres, questions, affirmations. **Familjen Grotesk** : commandes, explications, statuts. Les deux polices sont hébergées localement.
- Logo : fil blanc et plomb orange clair, sur fond sombre. La favicon a la même forme.
- Dans l'app, l'orange clair signale la preuve ou l'action principale, rien d'autre. Sur la page, seul le chiffre est en orange plein. Le passage qui l'entoure a un fond très clair et un trait dans la marge : orange pour une preuve, vert pour un passage proche.
- Grandes surfaces vertes pour l'accueil et la bibliothèque, surfaces claires pour la lecture.
- Ni coche, ni vert de validation, ni score de confiance.

| Couleur | Valeur |
|---|---|
| Fond | `#0F4A46` |
| Plan | `#1D6B64` |
| Preuve | `#FFB37A` |
| Fil sur sombre | `#FF8F45` |
| Fil sur clair | `#B84E0E` |
| Page | `#FFFFFF` |
| Table | `#C9DDD7` |
| Encre | `#10312F` |
| Texte doux sur sombre | `#D5E8E3` |
| Voile | `#EDF5F2` |
| Texte second sur clair | `#47645F` |
| Passage proche | `#DDF1EB` |

## Accueil

- À gauche, le titre, une phrase et l'import. À droite, une pile de feuilles vue de trois quarts : du texte et un petit tableau sans chiffres, avec une case orange. Un fil descend du haut de l'écran et le plomb se pose à côté de la case.
- À l'arrivée, le plomb oscille une seule fois, une seconde, puis s'arrête. Aucun mouvement si l'utilisateur les réduit. Le dessin est masqué sur petit écran.

## Bibliothèque, étape 3

- Une pile d'articles vue par la tranche : 56 à 76 px par article, un peu plus épais quand il a plus de pages. Le nombre de pages est toujours écrit.
- Le marque-page apparaît quand la lecture a dépassé la première page. Sa hauteur correspond à l'avancement, et « page 8 sur 15 » reste écrit.
- « Importer un article », en orange, reste visible pendant le défilement.
- Recherche par titre et auteur, tri, reprise de lecture en un clic, version visible avant ouverture, suppression dans un menu avec confirmation.
- Avec 100 articles d'essai : tout reste utilisable au clavier, le filtre et la position sont conservés au retour, un message clair s'affiche si rien ne correspond.

## Import, étape 3

États : lecture en cours avec annulation, mauvais article renvoyé, article déjà présent, PDF sans texte, arXiv qui ne répond pas. Une erreur montre un plomb vide, rien de plus.

## Recherche, étape 4

- « Chercher » affiche seulement les passages les plus proches, avec « Ils ne répondent peut-être pas à ta question », bien visible. Aucun passage ne s'ouvre seul : l'étudiant choisit.
- Un passage montre sa page, sa section et trois lignes. À 1440 × 900, trois passages sont visibles sans défiler. Le passage choisi montre son texte complet et « Copier avec la référence ». La référence APA n'apparaît qu'après la copie.
- Un tableau choisi, ou un chiffre dans un tableau, s'affiche avec le titre et les en-têtes du tableau. Si tout ne tient pas, la ligne reste à l'écran et le panneau écrit les en-têtes.
- « Par où commencer ? » propose les six questions du cadrage. En choisir une la place dans le champ et montre des sections où lire, choisies d'après leurs titres. Si aucun titre ne convient, Aplomb le dit et lance la recherche. Le texte reste modifiable. Les tableaux proposés sont ceux que ces sections citent ou contiennent, car un tableau est souvent imprimé avant le titre de sa section.
- Le glossaire est signalé « Explication d'Aplomb, absente de l'article », avec sa source.

## Réponse, étape 6

- « Rédiger une réponse » est une action séparée, visible seulement si un modèle est disponible.
- La limite reste toujours visible : « Aplomb contrôle les chiffres, pas le sens : une phrase peut être fausse. » Le nom du modèle est dans un détail dépliable. Si la rédaction se fait sur une autre machine, c'est écrit aussi.
- L'affirmation choisie affiche sa provenance en texte : ligne, mesure, condition, tableau ou section, page. Une information inconnue est omise, jamais inventée.
- Pour un chiffre de tableau, l'affirmation est une ligne recopiée par Aplomb : tableau, ligne, colonne, valeur. Les mots du modèle ne sont pas affichés.
- Statuts : « Chiffre retrouvé dans le tableau », « Chiffre retrouvé dans le passage », « Deux valeurs dans l'article », « À vérifier dans le passage ». Preuve non trouvée : plomb vide.
- « Deux valeurs dans l'article » : seulement si les deux passages sont retrouvés et portent sur le même modèle, la même mesure et la même condition. Aplomb montre les deux sans choisir et ne promet pas de détecter toutes les divergences.
- Ouvrir les affirmations non confirmées ne change ni l'affirmation choisie, ni la page, ni la position de lecture.
- Panne : « Le modèle de rédaction ne répond pas ». Les passages restent consultables.
- « Voir en volume » devient « Déplier la preuve ».

## Fil et rail, étape 6

- Le rail est une fine règle graduée, fixe au-dessus du PDF, avec un petit chariot. Le fil part de l'élément choisi, suit le rail, puis descend jusqu'au plomb. Il ne passe jamais sur du texte.
- Chiffre d'un tableau : le fil descend à côté du chiffre. Si la place est prise, il descend dans la marge, et un trait horizontal le relie au chiffre, seulement si ce trait ne barre rien.
- Chiffre d'un paragraphe : le fil descend tout droit dans la marge, à la hauteur de la ligne, sans trait. Entre deux colonnes, il reste à côté de la sienne. Si la place est prise, il passe de l'autre côté.
- « Où est ce chiffre ? » utilise aussi le fil, pour l'endroit choisi. Le panneau garde « Il ne dit pas si ce nombre est juste ». Un passage proche n'a ni fil, ni orange.
- Le fil suit le défilement et le zoom. Il disparaît si sa cible sort de l'écran.
- Fil continu : chiffre retrouvé. Fil en tirets : à vérifier. Plomb vide : preuve non trouvée.
- Environ 0,6 seconde, interruptible, sans mouvement si l'utilisateur réduit les animations.
- Le fil s'atténue après s'être posé. L'affirmation et le chiffre restent bien visibles.
- À tester : chiffres voisins, passage en bas de page, changement de page, cinq sélections rapides, zoom à 200 %.

## Petit écran

- Deux onglets, « Questions » et « Article ».
- L'en-tête tient sur une ligne, les commandes du PDF aussi.
- Choisir un passage ouvre l'article à sa taille imprimée, centré sur le passage. « Largeur » montre la page entière.

## Écarts connus avec les maquettes Figma

Les maquettes ont un léger retard sur ces règles : « Chercher » y mène à tort à la réponse rédigée, et la provenance en texte y manque. Ces règles font foi.
