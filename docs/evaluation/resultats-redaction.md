# Résultats du pilote : rédaction

Mesuré le 25 décembre 2026 avec `qwen3.5:4b`, sur la machine de l'auteur du projet (AMD Ryzen 7 7735U, 32 Go, sans carte graphique dédiée). Résultats exploratoires, sur trois articles.

## En bref

**La rédaction échoue. Elle reste désactivée par défaut et marquée expérimentale.**

> **Le contrôle a changé depuis cette mesure.** Après le pilote, une relecture a trouvé d'autres phrases fausses acceptées, et elles ont été corrigées. Un chiffre de tableau est maintenant recopié par Aplomb, sans les mots du modèle ([ADR 0004](../adr/0004-controler-les-affirmations-par-type.md)). **Les résultats ci-dessous ne valent donc pas pour la version actuelle.** Elle n'a pas été mesurée : il faut de nouvelles questions.

| Critère du [protocole](protocole-pilote.md) | Résultat | Atteint |
|---|---|---|
| Au moins 8 réponses utiles et étayées sur 12 | **1 sur 12** | Non |
| Abstention sur les 3 questions sans réponse | 3 sur 3 | Oui |
| Aucun chiffre faux ou mal attribué affiché | Aucun repéré, mais **un seul chiffre affiché** | Trop peu de cas pour conclure |
| Réponse en moins de 60 s | Médiane 33,3 s, **maximum 62,1 s** | Non, une réponse sur 15 dépasse |
| Retraits et abstentions à tort publiés | Ci-dessous | Oui |

## Avant de lire les chiffres

- **Les jugements sont provisoires, à valider par Aymen.** Ils ont été écrits par l'agent d'IA qui a aussi écrit le contrôle. Il savait quel modèle répondait.
- Modèle, consigne et contrôle ont été figés au commit `73b658f`, puis mesurés une seule fois. **Ces résultats ne valent que pour cette version.** Si l'un des trois change, il faut une autre passe avec de nouvelles questions.
- La consigne et le contrôle ont été réglés sur 19 autres questions, posées à l'article de mise au point. **En revanche, 12 de ces 15 questions avaient déjà servi à régler la recherche de passages.** On ne peut donc pas dire qu'elles n'ont servi à aucun réglage.
- Un premier essai a été coupé après 2 questions par la fermeture de l'application. Ses réponses n'ont pas été lues, et tout a été refait.

## Les 12 questions avec réponse

| Question | Bon passage fourni | Réponse | Utile et étayée | Pourquoi |
|---|---|---|---|---|
| gcn-1 | Non | Abstention | Non | Abstention à tort, due à la recherche |
| gcn-2 | Oui | 1 phrase juste | Non | Ne répond pas à la question |
| gcn-3 | Oui | 1 phrase juste | Non | Un élément indispensable sur trois |
| gcn-4 | Oui | 2 phrases justes | Non | Reformule la question, sans la raison |
| ppo-1 | Oui | Phrase retirée | Non | **Bonne valeur, 274,8, retirée à tort** |
| ppo-2 | Non | 1 phrase douteuse | Non | Généralise l'exemple d'une figure |
| ppo-3 | Non | **1 phrase fausse** | Non | Dit le contraire de l'article |
| ppo-4 | Oui | 1 phrase juste | **Oui** | |
| qlora-1 | Oui | Phrase retirée | Non | Bonne valeur, 97,8 %, mais mauvais passage cité |
| qlora-2 | Oui | 1 phrase juste | Non | Ne dit pas que le modèle de base est gelé |
| qlora-3 | Oui | 1 phrase juste, **1 fausse** | Non | Confond les notes et l'accord entre les notes |
| qlora-4 | Non | 1 douteuse, **1 non soutenue** | Non | La raison demandée manque |

Un jugement moins strict accepterait gcn-3. Le critère resterait très loin.

## Ce qui a été affiché

| | Nombre |
|---|---|
| Affirmations affichées | 12 |
| dont chiffre retrouvé dans le passage | 1 |
| dont à vérifier dans le passage | 11 |
| Jugées justes | 7 |
| Jugées douteuses | 2 |
| **Jugées fausses ou non soutenues** | **3** |
| Affirmations retirées | 2 |
| Chiffres non contrôlés | 0 |
| « Deux valeurs dans l'article » | 0 |
| Unités oubliées | 0 |
| Pannes ou sorties invalides | 0 |
| Abstentions à tort | 1, sans le bon passage |

Trois leçons :

1. **Les phrases sans chiffre sont le point faible.** Les trois phrases fausses n'ont aucun chiffre. Aplomb les marque « À vérifier dans le passage », et rien de plus.
2. **Le contrôle est sévère.** Les deux valeurs retirées étaient les bonnes. Pour ppo-1, le mot « algorithme » n'est pas dans la liste des mots acceptés autour d'une valeur de tableau. Le contrôle n'a pas été assoupli après coup : ce serait un réglage sur le pilote.
3. **Le modèle répond souvent à côté.** Dans 8 cas sur 12, il avait pourtant reçu un bon passage.

## Durée et mémoire

| | Pilote, 15 questions | Mise au point, 19 questions |
|---|---|---|
| Médiane | 33,3 s | 38,8 s |
| Maximum | 62,1 s | 83,8 s |

L'essentiel du temps sert à lire les passages : 58,9 s sur 62,1 s pour la réponse la plus longue. La mémoire d'Ollama est montée à 8,4 Go.

**Ces durées dépendent beaucoup de ce que la machine fait d'autre.** Plus tard, dans l'application, pendant qu'un autre programme occupait le processeur, une réponse a pris **113 s**.

Vérifié le même jour dans un navigateur, avec le vrai modèle et *Attention Is All You Need* :

- les passages s'affichent en 1 s environ, sans attendre la rédaction ;
- on peut ouvrir un passage pendant que le modèle travaille ;
- « Annuler la rédaction » arrête le calcul ;
- une nouvelle question arrête aussi le calcul précédent.

## Choix du modèle

Comparaison sur les 19 questions de mise au point, avec la même consigne. **Elle n'a pas été jugée à l'aveugle**, contrairement au protocole.

| Modèle | Médiane | Maximum | Pannes | Observation |
|---|---|---|---|---|
| **qwen3.5:4b** | 38,8 s | 83,8 s | 1 | Le moins de phrases fausses. Retenu |
| ministral-3:3b | 34,4 s | 71,0 s | 3 | Plus de pannes |
| granite4:3b | 31,2 s | 82,4 s | 0 | Ne s'abstient jamais, écrit parfois en anglais |

## Le cas 41,8 et 41,0

Aplomb réunit bien les deux valeurs d'*Attention Is All You Need*, dans les deux sens. Ce cas a servi au réglage : c'est un **test de non-régression**. Il ne prouve pas qu'Aplomb trouve les divergences d'autres articles. Dans le pilote, aucune n'a été signalée.

## Ce qui reste à faire

- Valider ou corriger ces jugements, avec la feuille prévue. Elle contient des extraits d'articles : elle reste donc hors du dépôt. [`evaluation/feuille_redaction.py`](../../evaluation/feuille_redaction.py) la génère.
- Observer un étudiant.
- Écrire de nouvelles questions, puis mesurer la version actuelle.

Détail de chaque réponse : [`redaction.json`](../../evaluation/resultats/redaction.json).
