# Résultats du pilote : recherche

Mesuré le 25 décembre 2026, sur la machine de l'auteur du projet (AMD Ryzen 7 7735U, sans carte graphique dédiée). Résultats exploratoires, sur trois articles. Ils ne prouvent aucune performance générale.

## En bref

- Le critère demande au moins **9 questions sur 12** avec un passage attendu dans les 5 premiers.
- La recherche initiale a échoué : **4 sur 12**.
- Corrigée, elle obtient **8 sur 12** sur ces mêmes questions, et **9 sur 12** sur 12 nouvelles questions jamais utilisées pour la régler. Soit **17 sur 24**.
- Le critère est donc atteint sur les nouvelles questions, sans marge, et manqué d'une question sur les premières. Ce n'est pas suffisant pour activer la rédaction par défaut.

## Avant de lire les chiffres

- **Les questions et les annotations ont été écrites par des agents d'IA**, à partir du titre et du résumé seulement pour les questions, puis de l'article entier pour les annotations. Le protocole prévoyait un étudiant extérieur et l'auteur du projet. Elles sont **provisoires, à valider par Aymen**, avec la [feuille de validation](feuille-de-validation.html).
- Les annotations ont été enregistrées dans Git **avant** la recherche correspondante. Aucune n'a été changée ensuite.
- Deux questions de PPO ont été remplacées avant toute recherche, car l'article n'y répondait pas. Le texte d'origine et la raison sont dans [`questions.json`](../../evaluation/questions.json). L'agent qui a écrit les remplaçantes avait lu l'article.
- GCN avait déjà servi à vérifier deux repères de lecture à l'étape 4. Aucun réglage n'en a été tiré.
- **Aucun étudiant n'a été observé.** Cette partie du protocole reste à faire.

## Première mesure : échec

| Recherche | Passage attendu dans les 5 premiers |
|---|---|
| multilingual-e5-small | 4 sur 12 |
| GTE multilingue | 5 sur 12 |
| MiniLM, prévu pour l'anglais | 3 sur 12 |
| BM25, recherche de mots | 2 sur 12 |

Détail : [`recherche-1-initiale.json`](../../evaluation/resultats/recherche-1-initiale.json). GTE ne gagne qu'une question : la règle de choix, qui en demande deux, garde e5-small.

## Correction

Le bon passage était souvent parmi les 20 premiers (11 questions sur 12), mais mal classé. Aplomb relit donc ces 20 passages avec un second modèle, qui lit la question et le passage ensemble.

Réglage fait sur les 12 questions **déjà vues** et sur 16 questions portant sur l'article de mise au point.

| Essai | Premières questions | Mise au point | Décision |
|---|---|---|---|
| Encodeur seul | 4 sur 12 | 12 sur 16 | Point de départ |
| Encodeur et BM25 réunis | 2 sur 12 | Non mesuré | Rejeté |
| Phrases séparées | 5 sur 12 | 13 sur 16 | Rejeté, gain faible |
| Phrases séparées et BM25 réunis | 3 sur 12 | 11 sur 16 | Rejeté |
| **Relecture des 20 premiers, petit modèle** | **8 sur 12** | **14 sur 16** | **Retenu**, environ 0,4 s |
| Relecture des 30 premiers | 7 sur 12 | 15 sur 16 | Équivalent, plus lent |
| Relecture par un modèle trois fois plus gros | 8 sur 12 | 13 sur 16 | Rejeté, environ 1,3 s |
| Relecture du passage et de groupes de trois phrases | 9 sur 12 | 14 sur 16 | Rejeté : une question de plus, trois fois plus lent |

## Confirmation

Douze nouvelles questions, écrites et annotées avant l'essai. Configuration figée dans Git, puis une seule mesure.

| Recherche | Nouvelles questions | Premières questions | Réponse médiane | Mémoire maximale |
|---|---|---|---|---|
| **Aplomb : e5-small, puis relecture** | **9 sur 12** | **8 sur 12** | 0,4 à 0,8 s | 1,4 Go |
| e5-small seul | 7 sur 12 | 4 sur 12 | 7 ms | 1,2 Go |
| GTE seul | 8 sur 12 | 5 sur 12 | 26 ms | 2,4 Go |
| MiniLM seul | 5 sur 12 | 3 sur 12 | 5 ms | 0,4 Go |
| BM25 seul | 4 sur 12 | 2 sur 12 | 1 ms | 0,2 Go |

Détail : [`recherche-confirmation.json`](../../evaluation/resultats/recherche-confirmation.json) et [`recherche.json`](../../evaluation/resultats/recherche.json). Indexation d'un article : 2 à 5 s avec e5-small, 5 à 20 s avec GTE.

**À prendre avec prudence :**

- Les nouvelles questions sont plus faciles : l'encodeur seul y trouve 7 réponses sur 12, contre 4 sur les premières.
- Certaines ont beaucoup de passages attendus. « Quel écart de score y a-t-il entre QLoRA en 4 bits et un finetuning classique ? » en a sept.
- Une question d'écart sur 12 peut venir du hasard.
- Les temps de réponse varient avec ce que la machine fait d'autre : 0,4 s pendant la confirmation, 0,8 s pendant la seconde mesure.

## Ce que la recherche rate encore

Sept questions sur 24 n'ont aucun passage attendu dans les 5 premiers : `gcn-1`, `ppo-2`, `ppo-3` et `qlora-4` dans le premier lot, `gcn-7`, `ppo-6` et `ppo-7` dans le second. Par exemple, « le jeu de données issu d'un graphe de connaissances » ne mène pas au tableau des scores, et « combien d'époques et quelle taille de minibatch » ne mène pas au tableau des réglages.

## Refaire la mesure

```bash
uv run python -m evaluation.recherche --pdf DOSSIER_DES_PDF --models DOSSIER_DES_MODELES
```

Les PDF et les modèles ne sont pas dans le dépôt. Le script indique comment les nommer.
