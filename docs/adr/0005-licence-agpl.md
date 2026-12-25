# Publier Aplomb sous AGPL 3.0

Statut : accepté, 24 décembre 2026. Complété le 25 décembre 2026 : deux composants incompatibles ou à risque sont gardés, sans distribution d'image.

Ce document est une lecture technique, pas un avis juridique.

Le dépôt est public et n'avait aucune licence. L'extraction repose sur PyMuPDF, distribué sous AGPL 3.0 ou licence commerciale. Aplomb est donc publié sous AGPL 3.0, ce qui permet de garder PyMuPDF sans acheter de licence.

## Deux composants gardés malgré leur licence

`regex` et Intel MKL (inclus dans PyTorch) posent un problème avec l'AGPL 3.0. L'[inventaire](../licences/README.md) sépare ce qui est confirmé de ce qui ne l'est pas, avec ses sources.

- Ils restent installés pour l'instant. Le dépôt ne contient aucun des deux.
- **Aucune image qui les contient n'est distribuée**, ni sur un registre, ni en fichier.
- Construire l'image soi-même, à partir du dépôt, reste le mode d'installation prévu.
- Leur remplacement par `onnxruntime` et `tokenizers` sera étudié à l'étape 4, en même temps que l'encodeur. L'[ADR 0002](0002-recherche-francaise-par-encodeur-multilingue-local.md) ne change pas d'ici là.

## Considered Options

- **Remplacer les deux composants tout de suite** : reporté à l'étape 4. Il faudrait retirer une bonne partie de l'ancien code avant d'avoir choisi l'encodeur.
- **Licence permissive avec `pypdfium2`** : écartée. Il faudrait refaire et revérifier la localisation des passages, déjà concluante avec PyMuPDF sur les premiers essais.
- **Aucune licence** : écartée. Personne ne saurait ce qu'il a le droit de faire du code.

## Consequences

- Si l'application est un jour ouverte à d'autres utilisateurs, il faudra leur proposer le code source correspondant ([AGPL](../../LICENSE), article 13).
- Aucun workflow ne publie d'image. En ajouter un demande d'abord de régler les deux composants ci-dessus.
- Le dépôt contient un inventaire des licences des dépendances, modèles et polices livrés avec Aplomb. Une licence incompatible bloque tout nouvel ajout.
- Les PDF des articles ne sont pas couverts : ils gardent la licence choisie par leurs auteurs et ne sont pas versionnés ici.
