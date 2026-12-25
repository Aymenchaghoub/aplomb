# Cadrage de la V1 d'Aplomb

Statut : figé le 24 décembre 2026. Complété le même jour avec les résultats de l'étape 2, puis le 25 décembre 2026 avec la règle des chiffres non contrôlés.

Ce document rassemble ce que les ADR ne disent pas : périmètre, étapes et idées reportées. En cas de contradiction, la sécurité et l'honnêteté des preuves passent d'abord, puis les [règles V2](design/REGLES-V2.md), puis les [ADR](adr/), ce cadrage, l'[identité visuelle](design/identite-visuelle.md) et le [protocole du pilote](evaluation/protocole-pilote.md), enfin `docs/audit/` et les anciennes maquettes.

## Périmètre

- Un étudiant lit un article de ML hors de sa spécialité. Questions et réponses en français, passages en anglais.
- Application locale, mono-utilisateur, un article lu à la fois, bibliothèque conservée sur la machine.
- Import depuis arXiv seulement. Sans version dans l'identifiant, la dernière est importée et affichée. Une version retirée sans PDF donne une explication, sans repli silencieux.
- API FastAPI conservée.
- React, TypeScript, Vite et PDF.js. Streamlit est gelé, puis supprimé à la fin de l'étape 4.
- Glossaire français-anglais relu et sourcé : environ 40 termes courants, plus ceux des articles du pilote. Aucune explication générée.
- Rédaction en option, avec Ollama en local. Une API est possible, désactivée par défaut.
- Docker Compose sur `127.0.0.1`. Aucun déploiement ni publication automatique.
- Aplomb n'affiche aucun score de confiance ni jugement de fiabilité sur un article.

## Étapes

| Étape | Contenu | Terminée quand |
|---|---|---|
| 1. CI | Inspecter les images déjà sur GHCR, retirer la publication, archiver l'ancien projet, avertir en haut du README, ajouter les licences | Rien n'est publié. La CI construit et teste seulement l'image de l'API. L'image Streamlit n'est plus construite, son code reste gelé jusqu'à l'étape 4 |
| 2. Prototype | Surlignage d'une phrase simple, d'un passage sur deux lignes, d'un texte répété, d'une cellule et d'un exposant | Les trois premiers cas sont exacts à deux zooms. Cellule et exposant sont exacts ou signalés incertains |
| 3. Import | Bon article, bonne version, passages localisés, fiche d'identité, bibliothèque et états d'import. Le paquet `app` devient `aplomb` | Un réimport ne crée pas de doublon, un échec ne casse pas l'existant. Les trois cas de tableau et de note que le prototype ne détecte pas sont testés et signalés, comme structure ambiguë, ou comme position incertaine et lecture douteuse ([ADR 0001](adr/0001-separer-position-et-soutien.md)) |
| 4. Lecture | Passages proches, glossaire, repères de lecture, copie de la référence. Encodeur provisoire : `multilingual-e5-small`. Étudier en même temps le remplacement de PyTorch et `regex` ([ADR 0005](adr/0005-licence-agpl.md)) | Sans réseau ni LLM après l'import, au clavier, recherche en moins de 2 s sur la machine de l'auteur, en CPU, article importé et encodeur chargé. README testé sur une installation propre, Streamlit supprimé |
| 5. Pilote, recherche | Choix de l'encodeur, un étudiant observé | Critères du protocole |
| 6. Pilote, rédaction | Affirmations contrôlées, abstention déclarée, fil et rail, « Déplier la preuve », un étudiant observé | Critères du protocole. Sinon, la V1 sort en lecture seule |

Détail de l'étape 1 :

- Faux benchmark (CSV, script, notebook 03) dans `archive/benchmark-synthetique/`. Notebooks 01 et 02 archivés à part. `make benchmark` est retiré.
- `ui_ux_design_system.md` dans `archive/ancienne-interface/`.
- Avertissement court en haut du README : projet en refonte sous le nom Aplomb, ancien benchmark synthétique retiré, fonctionnalités décrites non garanties. La réécriture complète se fait à l'étape 4.

### Résultats de l'étape 2

**Terminée le 24 décembre 2026.** Décision : continuer avec avertissement. PDF.js surligne correctement un passage localisé par PyMuPDF, mais une cellule de tableau reste incertaine par défaut.

**Phrases du PDF de test.** Les cinq cas (phrase simple, passage sur deux lignes, texte répété, ligatures, mot coupé) sont exacts à deux zooms et deux densités d'écran, soit 20 configurations sur 20, dans Chromium puis dans Firefox.

**Cellules**, cases vides comprises, dans Chromium :

| PDF | Cellules | Exactes | Incertaines | Fausses |
|---|---|---|---|---|
| PDF de test, tableau 1 | 20 | 20 | 0 | 0 |
| *Attention Is All You Need*, tableau 2, premier lancement | 38 | 31 | 2 | 5 |
| *Attention Is All You Need*, tableau 2, après correction | 38 | 31 | 7 | 0 |

- Les cinq cellules fausses avaient la bonne valeur, la bonne ligne et la bonne colonne, mais leur surlignage recouvrait un filet. Leur position est maintenant incertaine, mais leur structure est reconnue. Seules les deux valeurs centrées sous deux colonnes ont une structure ambiguë.
- Après correction, 24 des 29 valeurs à colonne unique de l'article sont exactes, soit 83 %. Le seuil fixé avant la mesure pour continuer sans avertissement était de 90 %.
- Les exposants testés sont justes. Les deux appels de note numériques testés ne deviennent pas des exposants.

**Limites**

- Deux tableaux mesurés, de même forme : filets horizontaux, une ligne par modèle, au plus deux niveaux d'en-tête.
- La correction date d'après le premier lancement. Elle n'a pas été vérifiée sur un autre article.
- Trois cas ne sont pas détectés par le prototype. L'[ADR 0001](adr/0001-separer-position-et-soutien.md) rend leur test obligatoire à l'étape 3.
- La relecture du texte ne voit pas une zone décalée de 3 pt vers le bas. Seule la mesure l'a vue.

Le code, la méthode et les mesures restent sur la branche [`proto/pdf-highlight`](https://github.com/Aymenchaghoub/arxiv-rag-research-assistant/tree/proto/pdf-highlight/prototypes/pdf-highlight), conservée comme archive et jamais fusionnée. Détail dans les issues [#9](https://github.com/Aymenchaghoub/arxiv-rag-research-assistant/issues/9) et [#10](https://github.com/Aymenchaghoub/arxiv-rag-research-assistant/issues/10).

## CI

- Aucun contrôle obligatoire ne dépend d'arXiv ni d'un LLM.
- Le PDF de test est écrit pour le projet et versionné avec sa source. Son tableau reproduit le cas ByteNet.
- Les cas ByteNet, ByteNet dans un tableau de structure ambiguë, lecture douteuse, abstention, sortie invalide et retrait total utilisent des sorties de rédaction enregistrées. Ils testent les contrôles, pas le modèle. Dans le tableau ambigu et pour la lecture douteuse, la valeur ne doit pas s'afficher. Un nombre à deux décimales lu clairement, comme 23,75, reste contrôlé.
- Des tests unitaires ciblés sont permis pour les fonctions pures : lecture des nombres (en chiffres et en lettres, avec l'exception de « un » et « one » fixée par l'[ADR 0004](adr/0004-controler-les-affirmations-par-type.md)), unités et normalisation du texte.

### Encodeur dans la CI

1. Une tâche obligatoire restaure l'encodeur depuis le cache de GitHub Actions. La clé contient le modèle, sa révision figée et la liste des fichiers.
2. Si le cache est absent, elle télécharge seulement les poids `safetensors`, le tokenizer et la configuration à cette révision, soit environ 493 Mo.
3. Elle contrôle les empreintes SHA-256 attendues, puis lance les tests avec `HF_HUB_OFFLINE=1`.
4. Un téléchargement impossible ou une empreinte différente fait échouer la tâche. Un test ignoré la fait aussi échouer.

Les autres tests utilisent de faux vecteurs, clairement nommés comme tels. Seule limite : sans cache, cette tâche dépend de Hugging Face.

## Hors V1

- Fusion entre recherche dense et BM25, sauf échec du seuil de l'étape 5.
- Version publiée, correction ou rétractation, avec [Crossref et Retraction Watch](https://www.crossref.org/documentation/retrieve-metadata/retraction-watch/).
- Export de la référence en RIS ou BibTeX, pour [Zotero](https://www.zotero.org/).
- Export des questions posées à la rédaction, pour déclarer un usage de l'IA.
- Référence au format IEEE.

## Points ouverts

- Modèle de rédaction, à choisir à l'étape 6.
- Participation de l'étudiant, à confirmer.
- Mémoire et durées réelles des encodeurs, à mesurer.
