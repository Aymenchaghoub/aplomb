# Stocker dans SQLite, sans base vectorielle

Statut : accepté, 24 décembre 2026.

La V1 est locale, mono-utilisateur et lit un article à la fois, soit environ 100 passages. Le catalogue, les passages et les traces vont dans SQLite, les PDF dans un dossier. La recherche dense calcule toutes les distances, sans index approché. Chroma est retiré.

## Considered Options

- **Garder Chroma en version figée** : rejeté. Il ajoute un service à lancer, et l'audit a montré une incompatibilité entre client et serveur, des doublons au réimport et des collections créées par une simple lecture.
- **Une extension vectorielle de SQLite** : inutile à cette échelle.

## Conservation

- Articles, questions et réponses sont gardés jusqu'à leur suppression par l'utilisateur.
- Supprimer un article efface, après confirmation, son PDF, ses passages, son index, ses questions, ses réponses et ses traces techniques.
- Les traces techniques sont effacées après 30 jours.
- Les traces du pilote sont stockées à part, conservées, et ne contiennent aucune donnée personnelle sur les étudiants.

## Consequences

- Les anciennes collections Chroma ne sont pas converties : l'audit a montré qu'elles pouvaient contenir un autre article. On réimporte.
- À revoir si la recherche doit porter sur de nombreux articles à la fois ou servir plusieurs utilisateurs.
