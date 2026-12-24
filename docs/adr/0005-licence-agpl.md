# Publier Aplomb sous AGPL 3.0

Statut : accepté, 24 décembre 2026.

Le dépôt est public et n'avait aucune licence. L'extraction repose sur PyMuPDF, distribué sous AGPL 3.0 ou licence commerciale. Aplomb est donc publié sous AGPL 3.0, ce qui permet de garder PyMuPDF sans acheter de licence.

## Considered Options

- **Licence permissive avec `pypdfium2`** : écartée. Il faudrait refaire et revérifier la localisation des passages, déjà concluante avec PyMuPDF sur les premiers essais.
- **Aucune licence** : écartée. Personne ne saurait ce qu'il a le droit de faire du code.

## Consequences

- Proposer Aplomb en ligne obligera à donner accès au code source de la version utilisée.
- Le dépôt contient un inventaire des licences des dépendances, modèles et polices livrés avec Aplomb. Une licence incompatible bloque l'ajout.
- Les PDF des articles ne sont pas couverts : ils gardent la licence choisie par leurs auteurs et ne sont pas versionnés ici.
