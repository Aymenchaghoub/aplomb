# 01 · État réel au 24 décembre 2026

> **Note du 24 décembre 2026.** Ce document reste le constat ou la proposition d'origine. Décisions prises depuis : Streamlit est gelé puis supprimé à la fin de l'étape 4, les notebooks 01 et 02 seront archivés, Chroma sera retiré. Voir le [cadrage de la V1](../cadrage-v1.md) et l'[ADR 0003](../adr/0003-stockage-sqlite-sans-base-vectorielle.md) (stockage).

**Verdict — Reprise du dépôt avec reconstruction partielle du cœur RAG.** Le prototype sait extraire du texte, fabriquer des passages et retrouver de vrais extraits. Dans son parcours par défaut, il peut cependant sélectionner un autre article, le ranger sous l’identifiant demandé et renvoyer du texte de cet autre article. La génération distante échoue et le benchmark versionné est synthétique. Le produit actuel ne permet donc pas à un étudiant de vérifier une affirmation avec confiance.

## Le cas qui tranche

| Étape | Observation |
|---|---|
| Demande | L’exemple de l’interface et des notebooks est [1706.03762, Attention Is All You Need](https://arxiv.org/abs/1706.03762). |
| Résultat sans modification | L’API annonce 26 passages dans `arxiv-1706-03762`. Les trois sources du chat dense portent l’ID [2511.05535v1](https://arxiv.org/abs/2511.05535v1), un papier sur l’effondrement des modèles. Sa bibliographie cite l’article demandé en page 19. |
| Contrôle indépendant | Le PDF demandé, version 7, a 15 pages et donne 23 passages de 512 tokens. L’import par ID exact sur une copie de contrôle retrouve ce même fichier. |
| Conséquence | Le statut 200, le nombre de passages, le nom de collection et les 16 tests verts sur Chroma compatible ne démontrent ni l’identité du texte ni la fidélité de la réponse. |

## Périmètre et historique

- La copie existante est `<repo>`. Son origine correspond au [dépôt demandé](https://github.com/Aymenchaghoub/arxiv-rag-research-assistant). Arbre propre au départ. Le clone était superficiel. L’historique récupéré sans changer la révision contient 84 commits, une branche distante `main`, aucun tag observé. HEAD local et distant correspondent à [3a1bc52](https://github.com/Aymenchaghoub/arxiv-rag-research-assistant/commit/3a1bc520bfc946e636d626ba30c8b4556a49566f).
- 52 commits du 17 mars 2026 posent le squelette, l’import, le parsing, les premières stratégies et les workflows. 32 du 7 avril ajoutent notamment les routes, les moteurs, l’UI, le runner, le CSV et les tests. Le runner apparaît dans `8ef1c54`, le CSV rempli dans `43a7b2a`. Le jeu d’évaluation introduit par `c951721` reste vide. Aucune exécution GitHub Actions de type push n’a été retournée pour la tête lors de la consultation. L’état historique de la CI reste indéterminé.
- Examen des 53 fichiers suivis, dont 34 Python, trois notebooks avec code et sorties, configuration, verrou, deux workflows, images, fichiers de données et documentation. Aucun autre projet personnel utilisé comme modèle. Les huit documents sont une proposition et un relevé de preuves. Aucun changement de code applicatif dans ce dépôt.

## Inventaire fonctionnel

« Fonctionnelle et vérifiée » vaut pour le scénario précisé. « À revoir » désigne un mécanisme présent dont le comportement ou la validité demande une décision. « À supprimer » est une recommandation pour la reprise. Rien n’a été supprimé du dépôt.

| Fonction | État | Preuve ou limite |
|---|---|---|
| Installation verrouillée Python 3.11 | Fonctionnelle et vérifiée | 190 paquets installés, contrôle de cohérence réussi. Environnement de 7,7 Gio. |
| API FastAPI locale et OpenAPI | Fonctionnelle et vérifiée | Quatre routes métier visibles. Uvicorn local et appels HTTP réels. |
| Serveur Streamlit et formulaire | Fonctionnelle et vérifiée | Santé HTTP et parcours AppTest sur API réelle. Rendu visuel navigateur non vérifié. |
| Recherche arXiv libre et téléchargement | Partiellement fonctionnelle | Fichier et métadonnées réels obtenus. Un seul scénario de requête libre contrôlé. |
| Import fidèle par identifiant | Non fonctionnelle | Sélection erronée reproduite par le chargeur, le notebook, l’API et l’UI. T01. |
| Extraction PDF texte et pages | Fonctionnelle et vérifiée | Deux PDF anglais natifs lus, nombres de pages et passages contrôlés. |
| Sections, tableaux et équations | Partiellement fonctionnelle | Les sections débordent et la géométrie des cellules est perdue. |
| OCR, géométrie des preuves, surlignage PDF | Non implémentée | Le parseur conserve du texte sans rectangles. |
| Découpage récursif | Fonctionnelle et vérifiée | 92 passages sur le PDF témoin. Unité en caractères. |
| Découpage par tokens | Partiellement fonctionnelle | 23 passages, dont 22 dépassent la fenêtre MiniLM. |
| Découpage par phrases | Fonctionnelle et vérifiée | 72 passages avec les ressources NLTK installées. |
| Découpage par page | Fonctionnelle et vérifiée | 15 passages paginés, dont 12 dépassent MiniLM. |
| Découpage par section | À revoir | 86 passages sur des sections mal délimitées. |
| Découpage sémantique | À revoir | 20 passages, maximum 5 546 tokens. |
| MiniLM et recherche dense | Fonctionnelle et vérifiée | Vecteurs de dimension 384, écriture et lecture HTTP avec Chroma 0.5.23. Qualité limitée, voir 04. |
| GTE-large et BGE-M3 | À revoir | Présents dans la fabrique. GTE non concluant, benchmark BGE non exécuté. Aucun des deux n’est sélectionnable dans les routes. |
| Réimport, changement de stratégie, gestion des versions | Non fonctionnelle | 23 entrées deviennent 46. Pas d’isolation des variantes par construction. |
| Liste et suppression d’une collection via API | Fonctionnelle et vérifiée | Vérification sur une collection vide créée pour le test, liste avant et après. |
| BM25 utilisé directement | Fonctionnelle et vérifiée | Index construit explicitement, sauvegardé et relu. |
| Recherche sparse via ingestion standard | Non fonctionnelle | Aucun index lexical construit. Trois passages étrangers renvoyés dans le contrôle avec fichier global. |
| Fusion RRF en module | Fonctionnelle et vérifiée | Deux classements réels combinés dans le banc isolé. |
| Recherche hybride par l’API | Partiellement fonctionnelle | Mêmes trois indices que le dense sans fichier BM25. Mélange possible en présence du fichier. |
| Génération Mistral via Hugging Face | Non fonctionnelle | Méthode `post` manquante. Les réponses reçues sont des extraits de secours. |
| Affichage des extraits | Partiellement fonctionnelle | Métadonnées et texte de la dernière question, sans page pour les choix proposés. |
| Attributions vérifiables par affirmation, abstention contrôlée | Non implémentée | Consigne textuelle sans identifiants ni contrôle de justification. |
| Historique | Partiellement fonctionnelle | Messages en session, sans mémoire de dialogue dans la chaîne ni sources attachées à chaque tour. |
| Bibliothèque réouvrable, aide de lecture et interface française | Non implémentée | Article actif en session uniquement, libellés anglais. Une sonde en français ne valide pas le bilinguisme. |
| Réglage du jeton depuis Streamlit | À supprimer | Modifie le processus UI, pas le serveur séparé. S2. |
| Évaluation RAGAS dans l’interface | Non fonctionnelle | Import du module backend impossible dans le scénario testé. Aucun endpoint. |
| Évaluateur Python | Partiellement fonctionnelle | Appel réel tenté. Sans juge configuré, confusion entre score lexical et RAGAS. |
| Comparaison scientifique par `make benchmark` et CSV | À supprimer | Les scores proviennent du hachage des paramètres. Conserver l’historique en tant que démonstration synthétique. |
| Notebooks 01 et 02 | À revoir | Exécutables avec dépendances supplémentaires, résultats portant sur le mauvais papier. |
| Notebook 03 | À supprimer | Visualisation trompeuse de données synthétiques, avec écriture de démonstration possible. |
| Tests, lint, workflows | Partiellement fonctionnelle | Ruff passe. Tests dépendants de la version Chroma. Ni contrôle de types ni parcours réel complet en CI. |
| Docker Compose et surcharge de production | Partiellement fonctionnelle | Chroma et frontend démarrés. Incompatibilité de stockage, build API interrompu à l’export. La surcharge ajoute seulement LOG_LEVEL. |

## Décision de reprise

**Conserver** le dépôt, Python et uv, FastAPI, les tests utiles, PyMuPDF comme extraction de référence, MiniLM et BM25 comme points de comparaison. **Refactoriser** le chargeur, les découpeurs, les paramètres, les erreurs, les images et les contrôles d’intégration. **Réécrire** l’identité et le cycle de vie des index, la construction du contexte, les citations, la gestion des échecs et le protocole de mesure. **Retirer après validation** les scores synthétiques du parcours scientifique et, une fois le nouveau parcours validé, Streamlit. Une reconstruction complète ferait perdre les briques déjà testables sans résoudre le problème central de provenance.

## Guide de lecture

[Journal et commandes](02-tests-locaux.md) · [Défauts priorisés](03-audit-technique.md) · [Analyse scientifique](04-audit-rag.md) · [Produit étudiant](05-recadrage-produit.md) · [Architecture proposée](06-architecture-cible.md) · [Plan conditionnel](07-plan-de-reprise.md) · [Décisions et questions restantes](08-questions-ouvertes.md).
