# Contrôler chaque affirmation selon son type

Statut : accepté, 24 décembre 2026. Complété le même jour par la règle sur les cellules incertaines.

Vérifier qu'un chiffre figure dans le passage cité ne suffit pas : le 23,75 de ByteNet, attribué au Transformer pendant l'audit, était bien dans le passage. Le contrôle dépend donc du type d'affirmation, et son échec retire l'affirmation au lieu de la présenter comme une absence dans l'article.

## Contrôles et statuts affichés

| Affirmation | Contrôle automatique | Statut si le contrôle réussit |
|---|---|---|
| Chiffre issu d'un tableau | La rédaction fournit ligne, colonne, valeur et unité dans un format structuré. Le code compare avec la cellule extraite. Tout écart de ligne, de colonne ou de valeur entraîne le retrait. L'unité suit le tableau suivant. | « Chiffre retrouvé dans le tableau », avec ligne et colonne |
| Chiffre issu du texte | Le chiffre et son unité figurent dans le passage cité. | « Chiffre retrouvé dans le passage » |
| Sans nombre reconnu | Le passage cité existe. | « À vérifier dans le passage » |

Si le contrôle échoue, l'affirmation est retirée.

**Cellule incertaine.** Une cellule dont la position est incertaine, au sens de l'[ADR 0001](0001-separer-position-et-soutien.md), ne permet jamais d'afficher « Chiffre retrouvé dans le tableau ». L'affirmation devient « À vérifier dans le passage ». Une valeur absente du passage cité reste retirée.

Le type est déterminé par le code, pas par la rédaction. Un chiffre situé dans un tableau passe toujours le contrôle de tableau, même si la rédaction l'annonce comme du texte.

**Limite.** Retrouver un chiffre dans une phrase ne prouve pas qu'il est attribué au bon modèle ou à la bonne condition. L'interface le rappelle. Le mot « étayée » est réservé au jugement humain du pilote et n'est jamais affiché.

L'unité d'un chiffre de tableau est cherchée dans la cellule, puis l'en-tête, puis la légende.

| Unité dans le tableau | Unité annoncée par la rédaction | Résultat |
|---|---|---|
| Trouvée | Identique | Contrôle réussi |
| Trouvée | Différente | Affirmation retirée |
| Trouvée | Aucune | Valeur gardée. L'unité du tableau est affichée et identifiée comme telle. L'oubli est compté dans les traces |
| Introuvable | Une unité est annoncée | Affirmation retirée |
| Introuvable | Aucune | Valeur gardée avec sa ligne, sa colonne et la mention « unité non précisée » |

Les nombres sont lus selon la langue de chaque côté : « 28,4 » et « 4 000 » en français, « 28.4 » et « 4,000 » en anglais. Aucun arrondi.

## Nombres écrits en lettres

Un nombre écrit en lettres est contrôlé comme un chiffre quand il est reconnu. La comparaison porte sur la valeur : « huit », « eight » et « 8 » sont équivalents. S'il n'est pas reconnu, l'affirmation reste « À vérifier dans le passage ».

**Exception.** « un », « une », « a », « an » et « one » ne sont pas contrôlés comme des chiffres, sauf s'ils sont suivis d'une unité de mesure reconnue. En cas de doute, l'affirmation reste « À vérifier dans le passage ». C'est le cas de « 1 couche » dans la réponse face à « one layer » dans le passage.

## Abstention et pannes

La sortie structurée contient des affirmations, des abstentions, ou les deux. Une abstention déclare qu'aucun passage fourni ne répond, à toute la question ou à une partie nommée.

| Sortie de la rédaction | Affichage |
|---|---|
| Affirmations dont le contrôle réussit | Chacune avec son statut |
| Abstention sur toute la question | « Preuve non trouvée » et passages proches |
| Abstention sur une partie | « Preuve non trouvée » pour cette partie, le reste suit ses propres contrôles |
| Toutes les affirmations retirées | Message de retrait et passages proches, jamais « Preuve non trouvée » |
| Sortie invalide | Panne de rédaction et passages proches |

Seule une abstention déclarée produit « Preuve non trouvée ». Une sortie est invalide si elle ne respecte pas le format, si elle est vide, ou si elle contient à la fois une abstention totale et des affirmations.

La valeur fausse d'une affirmation retirée n'est jamais montrée, seulement gardée dans les traces. Le nombre d'affirmations retirées est mesuré et publié avec les résultats du pilote.

## Considered Options

- **Vérifier seulement la présence du chiffre** : rejeté, l'erreur ByteNet passerait.
- **Faire juger le soutien par un second LLM** : rejeté pour la V1. Il ajoute un juge non étalonné et du temps de calcul.

## Consequences

- « Transformer (big), EN-DE, 23.75 » doit échouer. La CI le teste avec une sortie de rédaction enregistrée, comme l'abstention, la sortie invalide et le retrait total. Ces tests portent sur les contrôles, pas sur le modèle.
- Une valeur calculée par le modèle, comme un écart entre deux scores, est retirée : elle ne figure pas dans le passage.
- Un tableau mal reconstruit sans que le doute soit détecté fait retirer des affirmations exactes. Le taux de retrait mesure aussi l'extraction.
- Si la cellule est incertaine, un chiffre présent dans le passage mais attribué à la mauvaise ligne n'est pas retiré. Il s'affiche « À vérifier dans le passage », jamais comme retrouvé.
- Aucun contrôle automatique n'établit le soutien d'une affirmation. Il se juge à la main.
