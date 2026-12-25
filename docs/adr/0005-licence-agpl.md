# Publier Aplomb sous AGPL 3.0

Statut : accepté, 24 décembre 2026. Complété le 25 décembre 2026 : les deux composants incompatibles ou à risque sont retirés.

Ce document est une lecture technique, pas un avis juridique.

Le dépôt est public et n'avait aucune licence. L'extraction repose sur PyMuPDF (paquet `pymupdf-lite`), distribué sous AGPL 3.0 ou licence commerciale. Aplomb est donc publié sous AGPL 3.0, ce qui permet de garder PyMuPDF sans acheter de licence.

## Deux composants retirés

`regex` et Intel MKL (inclus dans PyTorch) posaient un problème avec l'AGPL 3.0. Ils ont été gardés un temps, sans distribution d'image. `onnxruntime` et `tokenizers` les remplacent depuis l'étape 4, et l'ancien code qui en dépendait est supprimé. L'[inventaire](../licences/README.md) le vérifie dans l'image construite.

- Construire l'image soi-même, à partir du dépôt, reste le mode d'installation prévu.
- **Aucune image n'est distribuée**, ni sur un registre, ni en fichier. Les 87 paquets Debian de l'image de base ne sont pas inventoriés.
- Les polices Liberation livrées avec PDF.js sont sous GPL 2 avec exceptions. Aplomb ne les copie pas.

## Considered Options

- **Licence permissive avec `pypdfium2`** : écartée. Il faudrait refaire et revérifier la localisation des passages, déjà concluante avec PyMuPDF sur les premiers essais.
- **Aucune licence** : écartée. Personne ne saurait ce qu'il a le droit de faire du code.

## Consequences

- Si l'application est un jour ouverte à d'autres utilisateurs, il faudra leur proposer le code source correspondant ([AGPL](../../LICENSE), article 13).
- Aucun workflow ne publie d'image. En ajouter un demande d'abord d'inventorier l'image de base.
- Le dépôt contient un inventaire des licences des dépendances, modèles et polices livrés avec Aplomb. Une licence incompatible bloque tout nouvel ajout.
- Les PDF des articles ne sont pas couverts : ils gardent la licence choisie par leurs auteurs et ne sont pas versionnés ici.
