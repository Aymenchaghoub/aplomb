# 06 · Architecture cible proposée

> **Note du 24 décembre 2026.** Ce document reste le constat ou la proposition d'origine. Ne s'appliquent plus : la comparaison avec Chroma, la reformulation anglaise et le maintien de Streamlit. Voir l'[ADR 0001](../adr/0001-separer-position-et-soutien.md) (position), l'[ADR 0002](../adr/0002-recherche-francaise-par-encodeur-multilingue-local.md) (recherche en français), l'[ADR 0003](../adr/0003-stockage-sqlite-sans-base-vectorielle.md) (stockage), l'[ADR 0004](../adr/0004-controler-les-affirmations-par-type.md) (affirmations), l'[ADR 0005](../adr/0005-licence-agpl.md) (licence) et le [cadrage de la V1](../cadrage-v1.md).

**Choix recommandé pour la première version locale** — Un backend Python organisé par responsabilités, une API FastAPI, un frontend indépendant et une commande d’expérimentation. La V1 est locale, mono-utilisateur et limitée à un article actif à la fois. Aucun déploiement maintenant. L’API et la commande appellent les mêmes fonctions métier. Aucune migration n’a été engagée.

## Ce qui doit rester vrai

- Un papier identifié par sa version est immuable. Deux versions ne partagent jamais leurs références par accident.
- Un passage cité est retrouvable dans un artefact précis, même après un nouvel import.
- Tous les moteurs d’une expérience travaillent sur le même ensemble de passages autorisés. Une recherche ne crée aucun index.
- Une réponse et ses sources proviennent d’une seule sélection enregistrée. Une panne reste observable à chaque étape.
- Une mesure décrit une exécution identifiée. Une configuration sans observation ne produit aucun score.

## Circulation des données

```mermaid
flowchart TD
  U[Lecture locale] --> A[FastAPI]
  A --> I[Importer un article]
  A --> Q[Interroger un corpus]
  E[Commande expérimentale] --> I
  E --> Q
  I --> P[Résolution arXiv et extraction paginée]
  P --> S[PDF et catalogue de passages]
  S --> B[Construction des index]
  B --> C[Index publiés par version]
  Q --> R[Recherche et sélection sous budget]
  C --> R
  R --> T[Trace des passages sélectionnés]
  T --> G[Réponse et contrôle des citations]
  G --> F[Fiche de preuve ou abstention]
  F --> M[Évaluation par question]
  T --> M
```

### 1. Import et identité documentaire

Accepter un identifiant arXiv ou en extraire un depuis une URL arXiv reconnue. Résoudre via `id_list`, vérifier l’identifiant retourné et, si elle a été demandée, la version. Sinon, enregistrer la version effectivement reçue. Le [manuel arXiv](https://info.arxiv.org/help/api/user-manual.html#search_query-and-id_list-logic) distingue recherche textuelle et liste d’identifiants. Le téléchargement part d’une URL de confiance construite par le serveur. Conserver métadonnées, date, URL canonique, empreinte du PDF, nombre de pages et diagnostics.

Écrire dans un fichier temporaire privé, imposer des limites de taille, de durée et de pages, vérifier le PDF, puis publier atomiquement. Séparer document absent, limite distante, PDF corrompu et extraction vide. En cas d’échec, laisser l’ancienne version utilisable. Ne jamais afficher « prêt » pour zéro passage.

### 2. Extraction et découpage

Garder PyMuPDF pour la référence textuelle. Stocker pour chaque page le texte original, les blocs ordonnés et si possible les coordonnées. Associer les positions dans le texte normalisé à l’original. Afficher un avertissement pour les colonnes, symboles ou tableaux incertains. Comparer un autre extracteur sur ces pages avant tout remplacement.

Démarrer par des passages bornés par page et par paragraphe, avec une limite vérifiée par le tokenizer de l’encodeur, tokens spéciaux inclus. Si deux pages sont nécessaires, conserver les deux segments d’origine. Un numéro de section inféré reste une indication. Les autres stratégies restent accessibles dans les expériences.

### 3. Catalogue et index

| Entité | Identité et contenu minimal |
|---|---|
| Article | Identifiant canonique, version, empreinte du PDF, titre, auteurs, URL |
| Extraction | Article, version de l’extracteur, paramètres, pages, avertissements |
| Passage | Empreinte stable de l’extraction, configuration de découpage, page, positions et texte. Le texte seul ne distingue pas deux occurrences. |
| Corpus | Liste ordonnée et figée de versions et de passages, avec empreinte |
| Index | Corpus, tokenizer, modèle et révision, dimension, normalisation, distance ou paramètres lexicaux, état |
| Essai | Question, corpus, index, paramètres, candidats par moteur, passages fournis, réponse, citations, durée par étape et statut |
| Mesure | Essai, référence et version, méthode, juge éventuel, résultat ou motif d’indisponibilité |

**Stockage proposé.** SQLite pour le catalogue et les traces, PDF dans un répertoire géré. Au départ, calcul dense exact sur une matrice de vecteurs normalisés par index, associée à une liste d’identifiants, et BM25 sur ces mêmes identifiants. Enregistrer des données simples vérifiables, reconstruire les objets Python en mémoire. Conserver la possibilité de comparer avec Chroma en version épinglée avant de le retirer. Une base vectorielle distante devient pertinente si l’on mesure un problème de mémoire, de latence ou d’accès partagé.

Pour donner l’ordre de grandeur, 100 000 vecteurs de 384 nombres float32 occupent environ 154 Mo en données brutes. Mémoire du modèle, texte, copies et index lexicaux s’ajoutent. Ce calcul ne prédit aucune latence. Mesurer l’option exacte sur les corpus visés avant de figer le choix.

**Publication.** Construire dans un espace temporaire, vérifier comptage, dimensions, empreinte et correspondance des identifiants, puis basculer le pointeur du catalogue dans une transaction. Une seconde demande identique réutilise la version existante. Une variante de découpage produit un autre index. Isoler les échecs et prévoir une conservation explicite des anciens artefacts, sans effacement implicite.

### 4. Recherche, contexte et réponse

Une fonction de recherche reçoit le corpus, la question et la configuration. Elle renvoie une liste ordonnée de passages, rangs et scores bruts. Exécuter uniquement les moteurs demandés. Pour la fusion, joindre sur l’identifiant stable, tracer les deux rangs, départager les égalités de façon déterministe et signaler un moteur manquant. Séparer le nombre de candidats de la taille finale du contexte.

Sélectionner les passages une seule fois, dédupliquer les chevauchements, compter les tokens avec le tokenizer du générateur et réserver la sortie. Fournir des références locales telles que `[S1]` avec version, page et extrait délimité. Traiter le PDF comme une donnée non fiable. Vérifier après génération que les références existent et que chaque affirmation en possède une. Vérifier séparément que la preuve soutient effectivement l’affirmation, par annotation puis éventuellement par un juge calibré. Un identifiant valide ne démontre pas la fidélité.

Trois résultats métier sont attendus. La réponse étayée associe les affirmations aux preuves. Le manque de preuve indique les limites des passages consultés. Le mode extraits expose la panne ou la désactivation du générateur. Une erreur de recherche ou de stockage reste une erreur technique distincte. Calibrer toute règle de rejet sur des questions positives et négatives, jamais sur une distance arbitraire commune à tous les modèles.

### 5. Interface et exécution

Conserver la question étudiante en français, la requête anglaise éventuelle et les extraits anglais intacts. Le contrat de lecture distingue affirmation étayée, point sans preuve et aide pédagogique optionnelle. L’interface française leur réserve trois présentations distinctes. Les essais incluent le français dès les 15 questions du pilote sur 3 articles.

- L’API retourne les identifiants résolus, l’état d’import et les avertissements. La sélection d’un document existant fonctionne après redémarrage. L’interface ne recalcule aucune clé de stockage.
- Les limites de taille et les valeurs autorisées sont validées avant tout accès réseau. Erreurs structurées avec identifiant de trace, détails internes réservés aux journaux. Les secrets restent côté serveur.
- Au départ, un seul processus charge le modèle à la demande. Les imports longs ont un état persistant et consultable. Ne créer une file distribuée que si les contraintes de concurrence le justifient.
- La commande expérimentale accepte un manifeste et écrit dans un nouveau dossier par essai. Les notebooks lisent ces résultats sans les modifier. L’interface peut lancer la commande via l’API après stabilisation du protocole.

## Frontend cible et contrat de localisation

React + TypeScript + Vite pour la lecture, PDF.js pour afficher le fichier exact. Le prototype doit valider la correspondance entre positions extraites par PyMuPDF et rendu PDF.js. Proposer pour chaque preuve l’empreinte du PDF, un numéro de page explicite, le texte anglais original, des positions dans le texte et les rectangles correspondants. Documenter origine, unités, zone de recadrage et rotation. Transformer les rectangles selon la page et le zoom. Vérifier l’empreinte avant toute mise en évidence.

Le test de décision porte sur une phrase simple, un passage sur plusieurs lignes, une occurrence répétée et une cellule de tableau. À deux niveaux de zoom, le lecteur doit retrouver le bon extrait et aucune occurrence voisine. Si la localisation est incertaine, ouvrir la page avec un avertissement, sans surlignage trompeur. Un échec du prototype appelle une revue du contrat de localisation. Streamlit reste utilisable jusqu’à validation de l’ensemble du nouveau parcours.

## Préparation au déploiement, sans mise en ligne

- **Configuration.** Paramètres effectifs par variables d’environnement, validés au démarrage. Exemple sans secret. Aucun secret serveur dans les variables exposées au navigateur. Versions exactes Python, Node, dépendances, images et modèles avec révisions verrouillées.
- **Persistance.** PDF, catalogue, fiches, traces et index dans des emplacements explicites hors de la couche de l’image. Distinguer données de référence et caches reconstruisibles. Tester arrêt, recréation, relecture et restauration sur des données de test.
- **Santé.** Distinguer processus vivant et capacité à lire le catalogue, les artefacts et l’index. Exposer séparément la disponibilité de la génération optionnelle. Aucun contrôle de santé ne doit interroger arXiv ou un LLM distant.
- **CI obligatoire.** Lint et types Python et TypeScript, tests unitaires et d’intégration sur stockage réel isolé, parcours de bout en bout sur un PDF fixe local versionné et autorisé, puis construction des images Docker API et frontend. Préparer les ressources nécessaires localement pour les tests. Le parcours vérifie l’import local, la question française, la preuve anglaise, le lien et le surlignage ou l’absence de preuve. Les contrôles arXiv et LLM distants restent facultatifs. Construire les images ne vaut ni publication ni déploiement.
- **Documentation de livraison.** README exécuté sur machine propre avec trace des versions et commandes, architecture et flux de données, ADR motivant stockage, localisation PDF, frontend et modèles, protocole d’évaluation versionné et limites connues.

## Décisions sur les technologies

| Élément | Proposition et justification | Quand réexaminer |
|---|---|---|
| Python, uv, FastAPI, Pydantic, Ruff, pytest | Conserver. Unifier les paramètres, verrouiller l’exécution CPU et isoler les dépendances UI, évaluation, notebooks et GPU. | Tester une version Python plus récente après stabilisation. |
| Streamlit | Garder pour valider la fiche de preuve. Lever le couplage direct au backend et rendre les références navigables. | Retirer Streamlit après validation du parcours sous React + TypeScript + Vite + PDF.js, sous réserve de faisabilité du surlignage. |
| LangChain | Garder provisoirement les découpeurs utiles. Écrire explicitement la sélection et la génération pour maîtriser les traces et les erreurs. | Garder un adaptateur uniquement là où plusieurs implémentations sont réellement comparées. |
| MiniLM et BM25 | Conserver comme références expérimentales peu complexes. Versionner le tokenizer et la langue. | Modèle plus lourd ou multilingue seulement après comparaison contrôlée. |
| Générateur | Adaptateur local optionnel, accès distant explicite. Modèle et révision inscrits dans chaque essai. | Décider selon fidélité, latence et budget. L’essai local de l’audit ne sélectionne aucun gagnant. |
| RAGAS | Déplacer dans un groupe optionnel. Garder les sorties brutes du juge, les versions et les erreurs. | Retenir les métriques suffisamment concordantes avec la relecture humaine. |
| Docker Compose | Conserver pour vérifier la reproductibilité, versions et chemins de persistance explicites, contrôle de disponibilité et ports locaux. | Un déploiement partagé exige un cadrage de sécurité complémentaire. |

La transition se fait par comparaison avec la version gelée. Ne pas convertir silencieusement les collections existantes. Pour chaque ancien corpus, établir d’abord le lien entre le PDF et les métadonnées réelles, puis reconstruire dans un autre espace. Voir les [critères de passage](07-plan-de-reprise.md).
