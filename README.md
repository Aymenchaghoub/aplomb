# Aplomb

Aplomb aide à lire un article arXiv en anglais et à vérifier ce qu'on en dit. Tout se passe sur ta machine : l'article, tes questions et leurs réponses n'en sortent pas.

- Colle un identifiant arXiv. Aplomb vérifie que le PDF reçu est bien le bon article, dans la bonne version.
- Pose une question en français. Aplomb montre les passages proches et les entoure dans le PDF.
- Copie un passage avec sa page et sa référence APA.
- Un doute sur une position, un tableau ou un chiffre est toujours écrit.

> [!NOTE]
> Aplomb est en construction. L'ancien assistant RAG et son benchmark synthétique sont retirés : ses scores ne mesuraient rien. Ils sont [archivés](archive/README.md) avec un avertissement.

## Installer et lancer

Il faut [uv](https://docs.astral.sh/uv/) et [Node.js](https://nodejs.org/) 22.

```bash
make setup
make run
```

Ouvre ensuite http://127.0.0.1:8400. La bibliothèque est dans `data/aplomb/`.

### Avec Docker

```bash
make docker-up
```

L'adresse est la même. La bibliothèque est alors dans un volume Docker, séparé de `data/aplomb/`. `make docker-down` arrête l'application et garde les données. `make docker-delete-data` les supprime, après confirmation.

Si tu utilisais l'ancienne version, ses conteneurs et ses volumes ne sont pas touchés.

## Développer

```bash
make test
make lint
```

Les tests n'appellent jamais arXiv : un faux serveur le remplace.

| Dossier | Contenu |
|---|---|
| `aplomb/` | Application Python : import, lecture du PDF, recherche, API |
| `web/` | Interface React |
| `tests/`, `web/tests/` | Tests Python et tests dans un navigateur |
| `docs/` | Décisions, design, évaluation, licences, audit de l'ancien projet |

Le vocabulaire du projet est dans [`GLOSSARY.md`](GLOSSARY.md).

## Licence

[AGPL 3.0](LICENSE). Les composants tiers gardent la leur : voir l'[inventaire](docs/licences/README.md). Aucune image Docker n'est distribuée. Les articles gardent la licence choisie par leurs auteurs.
