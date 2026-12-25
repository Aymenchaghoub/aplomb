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
4. **PDF.** Suis les nouvelles versions du moteur de lecture : voir ci-dessous.

### Le moteur qui lit les PDF

Aplomb utilise `pymupdf-lite` 2.3, qui embarque MuPDF 1.28.7. C'est le même moteur que dans le paquet complet `pymupdf`, sans les modèles de mise en page et leurs dépendances, qu'Aplomb n'utilise pas.

**Les failles publiées, vérifiées dans le code source de MuPDF 1.28.7 le 25 décembre 2026 :**

| Faille | Effet | Dans 1.28.7 |
|---|---|---|
| CVE-2026-3308 | Écriture hors de la mémoire prévue, par une image piégée | Corrigée (commit `a26f0142e`), puis renforcée |
| CVE-2026-112036 | Mémoire libérée deux fois, jusqu'à 1.28.5 | Corrigée |
| CVE-2026-25556 | Mémoire libérée deux fois, codes-barres | Corrigée |
| CVE-2026-92413 | Arrêt du moteur, fichiers externes | Code absent : il a été ajouté après 1.28.7 |

Les autres failles lues portent sur des fonctions qu'Aplomb n'utilise pas : écriture de PDF, EPUB, outils en ligne de commande, lecteur Windows.

**Si une faille inconnue était utilisée**, voici ce qui la limite. Chaque PDF est lu dans un processus à part :

- 2 Go de mémoire et 180 secondes au plus. S'il plante, l'import échoue avec un message, et Aplomb continue ;
- sous Linux, il ne peut ouvrir aucune connexion, aucun autre fichier que ce PDF, ni lancer de programme. C'est aussi vrai dans le conteneur Docker ;
- si ta machine ne sait pas l'enfermer (Linux avant 5.13, ou autre système), la lecture a lieu quand même. Le journal d'Aplomb affiche alors `reading without confinement`.

Des PDF fabriqués exprès le vérifient à chaque modification du code : dessin sans fin, page qui gonfle en mémoire, image aux dimensions démesurées. Cette dernière faisait planter l'ancien moteur.

**Ce qui reste :**

- Trois corrections de MuPDF postérieures à 1.28.7 ne sont dans aucune version publiée. Elles portent sur le chargement progressif, le partage entre fils d'exécution, qu'Aplomb n'utilise pas, et un dépassement jugé très improbable par ses auteurs.
- Ton navigateur affiche aussi le PDF, avec PDF.js, sans exécuter les scripts du document.

**Articles déjà importés.** Ils gardent la lecture faite à l'import, avec leurs marque-pages et leurs questions. Le nouveau moteur coupe moins de phrases autour des formules. Pour en profiter sur un ancien article, supprime-le et importe-le de nouveau : son marque-page et ses questions sont alors perdus.
