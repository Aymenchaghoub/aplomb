# Installer Aplomb ailleurs, et ce qu'il faut savoir avant

Aplomb est fait pour **une personne, sur sa propre machine**. Ce guide explique les installations possibles et ce qui manque pour aller plus loin. Rien ici n'a été déployé : seules les deux premières parties ont été essayées.

## Sur ta machine, sans Docker

C'est l'installation conseillée. C'est aussi la seule où la rédaction avec Ollama marche sans réglage.

```bash
make setup
make run
```

Pour changer de port :

```bash
uv run python -m aplomb --port 8500
```

## Sur ta machine, avec Docker

```bash
make docker-up
```

L'image se construit sur ta machine. Le projet n'en distribue aucune : la raison est dans l'[ADR 0005](adr/0005-licence-agpl.md).

- Le port est publié sur `127.0.0.1` seulement.
- Le conteneur tourne sans droits particuliers, avec un système de fichiers en lecture seule.
- **Pas de rédaction dans Docker par défaut.** Depuis un conteneur, `127.0.0.1` désigne le conteneur lui-même : l'Ollama de ta machine n'est pas joignable. Pour rédiger, lance plutôt `make run`.

## Réglages

Tous ont une valeur par défaut. Ils se donnent par des variables d'environnement.

| Variable | Défaut | Rôle |
|---|---|---|
| `APLOMB_DATA` | `data/aplomb` | Dossier de la bibliothèque |
| `APLOMB_OLLAMA` | `http://127.0.0.1:11434` | Adresse d'Ollama |
| `APLOMB_WRITING_MODEL` | `qwen3.5:4b` | Modèle de rédaction |
| `APLOMB_REMOTE_WRITING` | `no` | `yes` autorise un Ollama situé sur une autre machine. Tes questions et des passages des articles y sont alors envoyés |

## Mettre à jour

Arrête Aplomb et copie `data/aplomb/` ailleurs. Puis, depuis le dossier d'Aplomb :

```bash
git pull
make setup
make run
```

Au démarrage, la base passe seule à la nouvelle version. Les articles, les PDF, les marque-pages et les questions restent. Les réponses rédigées sont effacées quand le contrôle des chiffres change, car l'ancien contrôle a pu laisser passer une erreur. Une base déjà mise à jour ne s'ouvre plus avec une version plus ancienne d'Aplomb : c'est à cela que sert la copie.

## Sauvegarder et déplacer la bibliothèque

Tout est dans le dossier `data/aplomb/`. Arrête Aplomb, puis copie le dossier entier : base SQLite, PDF et modèles de recherche.

### Si la base est perdue ou remplacée

Aplomb n'efface pas les PDF que sa base ne connaît pas. Au démarrage, il les déplace dans `data/aplomb/pdf-sans-bibliotheque/`, sous un nom lisible comme `arXiv-1706.03762v7-3f2a….pdf`. L'accueil et la bibliothèque les listent. Aplomb ne supprime jamais rien dans ce dossier.

- **Tu as une sauvegarde de la base.** Arrête Aplomb, remets `aplomb.sqlite3` à sa place dans `data/aplomb/`, puis relance. Les PDF mis de côté reviennent seuls, avec les marque-pages, les questions et les réponses de la sauvegarde.
- **Tu n'en as pas.** Dans l'application, clique sur « Restaurer » à côté de chaque PDF. Aplomb relit le fichier gardé et demande sa notice à arXiv : il faut une connexion. Les marque-pages, les questions et les réponses étaient dans la base : ils sont perdus.
- **Le PDF n'est pas reconnu.** Certains PDF ne portent pas la mention d'arXiv. Ouvre le fichier pour voir de quel article il s'agit, puis importe cet article.

Si la base est abîmée, Aplomb refuse de démarrer, dit quel fichier est en cause et ne touche pas aux PDF. Remplace ce fichier par une sauvegarde, ou déplace-le ailleurs pour repartir d'une bibliothèque vide.

Le sous-dossier `models/` peut être laissé de côté : Aplomb propose de le télécharger de nouveau.

## Sur un serveur, pour plusieurs personnes

**Déconseillé en l'état.** Il manque :

- **Des comptes.** Aplomb n'a ni connexion ni mot de passe. Toute personne qui l'atteint peut lire et supprimer la bibliothèque.
- **Une séparation des données.** Il n'y a qu'une bibliothèque, commune à tous.
- **Le chiffrement.** Aplomb parle en HTTP simple.
- **Des limites.** Une personne peut occuper toute la file d'import, ou le modèle de rédaction.

Aplomb refuse d'ailleurs toute adresse autre que `127.0.0.1` ou `localhost` (contrôle de l'en-tête `Host`). Ce refus est voulu : ne le contourne pas pour l'exposer.

Pour y accéder depuis une autre de **tes** machines, un tunnel SSH suffit et n'expose rien :

```bash
ssh -L 8400:127.0.0.1:8400 ma-machine
```

Ouvre ensuite http://127.0.0.1:8400 sur l'autre machine.

### Avant toute ouverture à d'autres

1. **Licence.** Aplomb est sous AGPL 3.0. Si d'autres l'utilisent par le réseau, tu dois leur proposer le code source de la version qui tourne, modifications comprises (article 13). C'est une lecture technique, pas un avis juridique.
2. **Articles.** Un article arXiv garde la licence choisie par ses auteurs. La licence arXiv par défaut ne permet pas de redistribuer le PDF.
3. **arXiv.** Les règles d'accès valent pour l'ensemble des personnes : une requête à la fois, trois secondes entre deux.
4. **PDF. À régler avant toute ouverture à d'autres utilisateurs.** Le moteur de lecture est concerné par une faille connue : voir ci-dessous.

### Le moteur qui lit les PDF

Aplomb utilise PyMuPDF 1.24.14, qui embarque MuPDF 1.24.11. Passer à une version récente change la lecture de certains tableaux, et trois tests échouent : la mise à jour demande donc un travail à part.

**Vérifié le 25 décembre 2026 :**

- CVE-2026-3308 concerne les versions de MuPDF jusqu'à 1.27.0. Un PDF piégé peut écrire hors de la mémoire prévue, avec un risque d'exécution de code. Le calcul en cause est identique dans notre version.
- Aplomb dessine des pages, et passe donc probablement par ce code.
- Pour PyMuPDF lui-même, la base OSV ne signale rien sur la version 1.24.14.
- Les autres failles de MuPDF dont le détail a été lu portent sur des fonctions qu'Aplomb n'utilise pas : codes-barres, écriture de PDF, EPUB, outils en ligne de commande.
- Chaque PDF est lu dans un processus à part, limité à 2 Go de mémoire et à 180 secondes, mais isolé ni du réseau ni du disque.

**Pas vérifié :**

- Aucun PDF piégé n'a été essayé sur Aplomb.
- CVE-2026-112036, annoncée jusqu'à MuPDF 1.28.5, n'a pas été étudiée. Une mise à jour ne réglera peut-être pas tout.
- Les notes de version de MuPDF depuis 1.24 n'ont pas été lues.

Tant que ce point est ouvert, n'importe que des articles dont tu connais la source. Un PDF déposé sur arXiv vient de ses auteurs : arXiv n'est pas une garantie contre un fichier piégé.
