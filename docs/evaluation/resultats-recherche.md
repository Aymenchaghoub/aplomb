# Résultats du pilote : recherche

Mesuré le 25 décembre 2026, sur la machine de l'auteur du projet (AMD Ryzen 7 7735U, sans carte graphique dédiée). Résultats exploratoires. Ils ne prouvent aucune performance générale.

## En bref

- **Une seule personne a jugé un passage affiché pour 24 questions.** Il répond vraiment dans **10** cas sur 24, et au moins en partie dans **17** cas sur 24. Pour les autres, aucun bon passage n'a été jugé : elles sont **non jugées**, ce qui n'est pas un échec.
- **Tous les autres chiffres sont provisoires**, dont les 41 autres questions vues une seule fois : 35 sur 41.
- **La recherche n'est plus réglée sur ces questions.** Un prochain réglage demandera de nouvelles questions.
- **Les six questions de départ** mènent au bon endroit dans 32 cas sur 39, dans huit autres articles. La recherche seule en réussit 19.
- **L'écart entre articles est grand** : 6 sur 6 pour BERT, 2 sur 6 pour les ondes gravitationnelles.
- Trois essais d'amélioration ont été **rejetés** par une règle écrite avant : l'ajout des titres de section, la reconnaissance des bibliographies par leur forme, et un avertissement fondé sur les notes basses.
- Le critère du pilote demandait 9 questions sur 12. Il est atteint sans marge sur le second lot, et manqué d'une question sur le premier. Ce n'est pas suffisant pour activer la rédaction par défaut.

## Avant de lire les chiffres

- **Les questions et les annotations ont été écrites par des agents d'IA**, à partir du titre et du résumé seulement pour les questions, puis de l'article entier pour les annotations. Le protocole prévoyait un étudiant extérieur et l'auteur du projet. L'auteur du projet en a [vérifié une partie](#validation-par-une-personne) : 31 passages, pour les 24 questions sur les quatre nouveaux articles. **Les autres restent provisoires.** La feuille que [`evaluation/feuille.py`](../../evaluation/feuille.py) génère contient des passages d'articles : elle reste donc hors du dépôt.
- Les annotations ont été enregistrées dans Git **avant** la recherche correspondante. Aucun passage attendu n'a été changé ensuite. Pour deux d'entre eux, seuls les premiers mots cités ont été mis à jour, car le nouveau moteur PDF les découpe autrement.
- Deux questions de PPO ont été remplacées avant toute recherche, car l'article n'y répondait pas. Le texte d'origine et la raison sont dans [`questions.json`](../../evaluation/questions.json). L'agent qui a écrit les remplaçantes avait lu l'article.
- GCN avait déjà servi à vérifier deux repères de lecture à l'étape 4. Aucun réglage n'en a été tiré.
- Les premières mesures, jusqu'à « Confirmation », datent de l'ancien moteur PDF. Avec le nouveau, le résultat est le même : 17 sur 24.
- **Aucun étudiant n'a été observé.** Cette partie du protocole reste à faire.

## Un score par groupe

Les questions n'ont pas toutes le même poids. Le premier groupe est le plus fiable : ses questions ont servi à mesurer la recherche, jamais à la régler.

| Groupe | Bon passage dans les 5 premiers | Articles | Annotations |
|---|---|---|---|
| **Questions vues une seule fois, quatre nouveaux articles** | **10 sur 24** en strict, **17 sur 24** avec « en partie » | 4 | **Un passage affiché par question, jugé par une seule personne** |
| Questions vues une seule fois, articles choisis pour leur bibliographie | 35 sur 41 | 7 | Provisoires |
| Questions de réglage | 17 sur 24 | 3 | Provisoires |
| Six questions de départ (bon endroit proposé) | 32 sur 39 | 8 | Provisoires |

- **« 69 sur 89 »**, le chiffre publié auparavant, additionnait les questions vues une seule fois (17 sur 24 et 35 sur 41) et celles de réglage (17 sur 24). Ce total mêlait des jugements d'une personne et des annotations provisoires : il n'est plus utilisé. Les questions de départ n'en faisaient pas partie : elles se mesurent autrement.
- **« Vue une seule fois »** veut dire que la recherche était déjà figée quand la question a été posée. Ces questions ont aussi servi à juger deux essais, les titres de section et les bibliographies reconnues par leur forme. Les deux ont été rejetés. Leurs articles ont aidé à corriger la lecture des bibliographies, sans changer le nombre de questions trouvées. Les scores ont ensuite été recalculés, pour vérifier que rien n'avait changé.
- **Les questions de réglage** sont celles du pilote. Douze ont servi à régler la recherche retenue (8 sur 12). Les douze autres l'ont d'abord confirmée (9 sur 12), puis ont servi à régler l'essai des titres de section et la note stable. Elles sont donc comptées ici, et non avec les questions vues une seule fois.

## Validation par une personne

**Une seule personne a jugé, l'auteur du projet**, le 25 décembre 2026. Personne d'autre n'a relu ces jugements. Ses réponses sont publiées telles quelles dans [`validation-recherche.json`](../../evaluation/validation-recherche.json) : 31 passages, soit 16 « oui », 8 « en partie » et 7 « non ».

### Accord avec les annotations

| Comparaison | Accord |
|---|---|
| « En partie » compte comme une réponse | **31 sur 31** |
| Seul « oui » compte | **23 sur 31** (74 %) |

**Les annotations ne distinguaient pas « oui » et « en partie ».** Un passage y est attendu, ou non. Une remarque libre signalait parfois une réponse incomplète, sans changer le compte. L'accord complet est donc à lire avec prudence :

- Les huit écarts sont tous du même type : un passage annoté comme attendu, jugé « en partie ».
- Les sept passages jugés « non » sont exactement ceux que les annotations n'attendaient pas.
- La feuille montrait surtout des passages attendus : 24 sur 31. Elle ne permet pas de savoir si les annotations ont oublié de bons passages.

### Les huit écarts

La personne n'a laissé aucune remarque. La dernière colonne est donc une lecture faite après coup par l'agent d'IA qui tient ce compte rendu.

| Question | Passage jugé « en partie » | Ce qui semble manquer |
|---|---|---|
| `bert-1` | Page 6, « Results are presented in Table 1. » | Un seul concurrent est chiffré. Les autres sont dans le tableau 1 |
| `bert-2` | Page 1, « BERT is conceptually simple and empirically » | Le score du modèle, mais pas celui des humains |
| `bert-5` | Page 8, « It has long been known that » | Agrandir le modèle aide, sans dire de combien les résultats baissent |
| `vit-2` | Page 8, « Figure 5 contains the transfer performance » | Un rapport, 2 à 4 fois moins de calcul, mais aucune durée |
| `vit-6` | Page 1, « When trained on mid-sized datasets such » | L'explication est coupée au milieu d'une phrase |
| `adam-3` | Page 2, « The algorithm updates exponential moving averages » | Ce qui est mis à jour, sans la formule |
| `adam-4` | Page 5, « To empirically evaluate the proposed method, » | Les modèles, sans les jeux de données |
| `adam-6` | Page 1, « We propose Adam, a method for » | Que la méthode marche dans ces cas, sans dire pourquoi |

`vit-6` est le seul de ces passages que la recherche n'affiche pas : il est au rang 6.

### Score des 24 questions

La recherche n'a pas été modifiée. Un passage affiché que la personne n'a pas jugé reste « non jugé ».

| Score | Trouvées | Ratées | Non jugées |
|---|---|---|---|
| **Large** : « oui » ou « en partie » dans les cinq premiers | **17 sur 24** | 0 | 7 |
| **Strict** : « oui » dans les cinq premiers | **10 sur 24** | 0 | 14 |

Ces scores sont des **minimums** : la recherche affiche 120 passages pour ces questions, et 96 n'ont pas été jugés. Le vrai score strict est donc entre 10 et 24, et le large entre 17 et 24. Aucune question n'est comptée comme ratée, car il aurait fallu juger ses cinq passages. Pour les sept questions non jugées au sens large, le premier passage affiché a été jugé « non », et les annotations provisoires n'attendent aucun des quatre autres.

La recherche actuelle a été relancée avant ce calcul. Les 24 rangs sont les mêmes, et les 24 passages jugés qui étaient affichés le sont encore, au même rang. Un seul passage affiché a changé, pour `bert-3`. Il n'avait pas été jugé. Ce relevé n'est pas dans le dépôt : la commande est [plus bas](#refaire-la-mesure).

Détail : [`resultats/validation-recherche.json`](../../evaluation/resultats/validation-recherche.json).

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

## Pourquoi sept questions échouaient

Analyse faite avant de chercher une solution, avec le nouveau moteur PDF, sur les sept questions ratées du pilote et sur une question générale posée à *Attention Is All You Need*. Entre parenthèses : le rang du premier passage attendu, d'abord par l'encodeur seul, puis après la relecture des 20 premiers.

| Question | Rang | Cause |
|---|---|---|
| `gcn-1` | 13, puis 20 | La question décrit le jeu de données sans le nommer. Le tableau 2 dit « NELL », et c'est un autre passage qui explique que NELL vient d'un graphe de connaissances. Il faut relier deux passages |
| `gcn-7` | 23, puis 23 | La réponse, « 20 par classe », est une phrase au milieu d'un long paragraphe sur les jeux de données. Deux passages de l'annexe parlent plus directement d'étiquettes par classe, mais pour un autre exemple |
| `ppo-2` | 22, puis 22 | L'article répond avec des symboles (« removes the incentive for moving rt outside of the interval »). Les passages qui parlent de mise à jour en mots courants passent devant |
| `ppo-3` | 9, puis 12 | La réponse est une ligne du tableau 2, « last 100 episodes ». La relecture préfère les phrases d'introduction, qui vantent PPO sur Atari |
| `ppo-6` | 6, puis 7 | Même tableau 2, juste derrière des passages proches du sujet |
| `ppo-7` | 5, puis 7 | Le tableau des réglages n'est pas compris. Son contenu est séparé de sa légende, et trois tableaux presque identiques se suivent : rien ne dit lequel concerne la robotique |
| `qlora-4` | 16, puis 6 | L'article compare d'abord les résultats de NF4. La raison, la forme des poids, est dans des passages de définition |
| Question générale sur *Attention* | 2, puis 5 | « La méthode » et « les autres méthodes » ne désignent rien dans l'article. La relecture donne une mauvaise note à tous les passages : leur ordre tient presque du hasard |

Trois causes reviennent :

1. **Un passage lu seul ne dit pas de quoi il parle.** Le titre de sa section, ou la légende de son tableau, le dit.
2. **La question et la réponse n'emploient pas les mêmes mots**, ou la réponse est répartie sur deux passages. Aucun essai simple ne règle ces cas.
3. **La note d'un passage dépendait de ses voisins.** Le modèle de relecture est compressé, et lisait les textes par quatre. Le même passage pouvait gagner ou perdre 0,87 point selon les trois autres. C'était un défaut du programme.

## Seconde correction : les titres de section, rejetés

Essais faits seulement sur des questions déjà vues, avec une note stable. Le détail n'est dans le dépôt que pour la recherche actuelle et l'essai en gras, sur les deux lots :

| Essai | Premier lot | Second lot | Mise au point |
|---|---|---|---|
| Recherche actuelle | 8 sur 12 | 9 sur 12 | 14 sur 16 |
| Titre de la section ajouté au passage | 7 | 10 | 16 |
| **Titre, ou légende du tableau mal lu** | **7** | **11** | **16** |
| Le même, dans la seconde lecture seulement | 8 | 11 | 14 |
| Avec 30 passages relus au lieu de 20 | 7 | 10 | 16 |
| Avec des groupes de trois phrases | 7 | 12 | 15 |
| Mélange des deux classements | 6 | 11 | 15 |

Ajouter une recherche de mots exacts n'a rien apporté. Cet essai-là a été mesuré avant de rendre la note stable.

L'essai en gras a été figé, puis mesuré **une seule fois** sur 24 nouvelles questions, posées sur quatre articles jamais utilisés : BERT, Vision Transformer, Adam et la première observation d'ondes gravitationnelles.

| Recherche | Nouveaux articles | Moyenne de 1 / rang | Réponse médiane |
|---|---|---|---|
| Avant | 17 sur 24 | 0,505 | 383 ms |
| **Note stable, retenue** | **17 sur 24** | 0,503 | 356 ms |
| Note stable et titres | 16 sur 24 | 0,511 | 395 ms |

**Décision : les titres sont rejetés.** La règle, écrite [avant la mesure](protocole-pilote.md), porte sur les 24 nouvelles questions. Elle demandait d'en trouver strictement plus ou, à égalité, de mieux classer les passages sans trop ralentir. Avec 16 contre 17, elle n'est pas remplie. Le gain vu pendant les réglages ne s'est pas reproduit ailleurs.

Pour être complet : sur les 48 questions réunies, les deux versions en trouvent 34, et les titres classent un peu mieux les passages (0,555 contre 0,539). Mais la moitié de ces questions a servi à les régler.

**La note stable est gardée**, non comme un progrès, mais parce qu'elle corrige un défaut : chaque passage est maintenant lu seul.

Le code rejeté est dans la branche [`feat/search-titles`](https://github.com/Aymenchaghoub/aplomb/tree/feat/search-titles), avec l'ordre des commits : questions, règle, puis correctifs de relecture, avant la mesure. Détail : [`recherche-nouveaux-articles.json`](../../evaluation/resultats/recherche-nouveaux-articles.json).

**À prendre avec prudence :**

- Ces quatre articles sont célèbres. L'agent qui a écrit les questions n'a reçu que les titres et les résumés, mais il connaissait sans doute déjà les articles.
- Une question d'écart sur 24 peut venir du hasard. La mesure ne prouve pas que les titres nuisent, seulement que leur gain n'est pas démontré.
- Ces 24 questions ont maintenant servi. Un prochain changement demandera de nouveaux articles.

## Bibliographie sans titre : deux essais, deux échecs

Certaines revues impriment leurs références sans titre. Aplomb les lit alors comme du texte, et elles prennent des places dans la recherche ([#70](https://github.com/Aymenchaghoub/aplomb/issues/70)). L'essai consistait à les reconnaître par leur forme : une longue suite numérotée ou triée par auteur. La règle, écrite [avant la mesure](protocole-pilote.md), demandait trois choses à la fois.

| Point de la règle | Première mesure, cinq articles | Seconde mesure, six autres articles |
|---|---|---|
| Aucun texte écarté à tort | **5 passages** d'un article | **7 passages** d'un article, et le titre d'une annexe dans un autre |
| Au moins 90 % des références reconnues, sans titre | 73 sur 74 | 206 sur 209 |
| Pas moins de questions trouvées dans les 5 premiers | 14 contre 14, sur 18 | **20 contre 21**, sur 23 |

**Décision : la reconnaissance par la forme est rejetée.** Elle retrouve presque toutes les références, mais dans *A variational eigenvalue solver*, elle a pris pour des références sept paragraphes d'une annexe, imprimée entre deux listes. Perdre un paragraphe est plus grave que voir passer une référence. Corriger encore en regardant ces articles, puis mesurer une troisième fois, reviendrait à chercher la mesure qui passe.

Un article avait pourtant gagné beaucoup : `gw170817-6` passait du rang 35 au rang 1. Le code reste dans la branche [`feat/untitled-bibliography`](https://github.com/Aymenchaghoub/aplomb/tree/feat/untitled-bibliography).

**Ce qui est gardé**, car aucune des comparaisons n'y montre de perte :

- le titre « References and Notes », et quelques autres, sont reconnus ;
- les figures, les tableaux, les annexes et les remerciements imprimés sous le titre « References » restent en général dans la recherche. Un cas connu échappe encore : une note imprimée au-dessus du titre de son tableau, au milieu des références.

Une comparaison à part, faite sur les 26 articles du réglage et des deux mesures, montre des textes et un découpage identiques. Deux bibliographies de plus sont reconnues, 30 passages sont rendus à la recherche, et aucun autre passage ne change. Ce relevé n'est pas dans le dépôt, et ces articles ont servi au réglage : il montre l'absence de régression, pas une performance. Une relecture a ensuite trouvé deux cas encore écartés à tort, un remerciement court et une note de tableau datée. Ils sont corrigés et testés. Un article déjà importé garde son ancienne lecture : pour en profiter, supprime-le et importe-le de nouveau.

**À prendre avec prudence :** ce tableau décrit la reconnaissance par la forme, qui n'est pas dans l'application. La question `graphene-3` a été retirée avant la mesure, car l'article n'y répond pas. Les annotations viennent d'agents d'IA et restent **provisoires, à valider par Aymen**. Détail : [`bibliographies-1.json`](../../evaluation/resultats/bibliographies-1.json), [`bibliographies-2.json`](../../evaluation/resultats/bibliographies-2.json), [`recherche-sans-titre-1.json`](../../evaluation/resultats/recherche-sans-titre-1.json) et [`recherche-sans-titre-2.json`](../../evaluation/resultats/recherche-sans-titre-2.json).

## Les six repères de lecture

« Par où commencer ? » propose six questions connues d'avance. Aplomb montre maintenant les sections de l'article dont le titre convient, au lieu de lancer la recherche. Mesuré une seule fois, sur huit articles jamais utilisés pour régler ce choix. L'un d'eux, sur le trou noir M87, a toutefois révélé un défaut de lecture, corrigé avant la mesure. La règle et les annotations étaient [écrites avant](protocole-pilote.md).

| Question | L'article répond | Trouvé par les sections | Trouvé en tout, repli compris | Avec la recherche seule |
|---|---|---|---|---|
| Problème | 8 | 8 | 8 | 2 |
| Méthode | 7 | 5 | 5 | 4 |
| Données | 6 | 4 | 5 | 5 |
| Mesure des performances | 6 | 4 | 5 | 3 |
| Résultats | 6 | 4 | 5 | 4 |
| Limites | 6 | 4 | 4 | 1 |
| **Total** | **39** | **29** | **32** | **19** |

Aplomb a proposé des sections dans 31 cas sur 39, et un passage attendu s'y trouvait 29 fois. Dans les 8 autres cas, il est revenu à la recherche, qui a réussi 3 fois. Les sections couvrent 19 % du texte et 3 pages, en médiane.

**Décision : gardé.** Les trois points de la règle sont respectés : 29 sur 31 pour 80 % demandés, 32 contre 19, et 19 % du texte pour un tiers au plus.

**À prendre avec prudence :**

- Une section est plus longue que cinq passages. Ce tableau ne dit donc pas que les sections sont plus précises, seulement que l'étudiant est envoyé au bon endroit.
- Une paire est réussie dès qu'un seul passage attendu se trouve dans les sections. Pour « Résultats » de XGBoost, Aplomb propose à tort « Split Finding Algorithms », à cause du mot « finding » : un seul passage attendu sur huit s'y trouve. Cette erreur est laissée telle quelle, car la version publiée doit être celle qui a été mesurée.
- Pour la méthode de l'article sur les haplotypes, les sections proposées couvrent 98 % du texte : elles n'aident pas à choisir.
- Les annotations viennent d'un agent d'IA. Elles sont **provisoires, à valider par Aymen**.

### Les sept échecs

| Paire | Cause |
|---|---|
| Données de *Adversarial Examples* ; méthode, mesure et résultats du trou noir M87 | Aucun titre reconnu ne convient, et la recherche ne trouve pas non plus. Dans M87, seuls trois titres sont reconnus |
| Limites de l'article sur les haplotypes | Pas de section de fin reconnue, et le bon passage est au rang 6 de la recherche |
| Limites de *The Google Similarity Distance* | La conclusion est proposée, mais les réserves sont dispersées dans le texte |
| Méthode de BEIR | « 9 Tasks », un morceau de figure ou de tableau, est pris pour un titre. La recherche seule réussissait |

Quand l'article ne répond pas à la question, Aplomb propose quand même des sections 4 fois sur 9. Pour les limites de U-Net et de XGBoost, il montre la conclusion en précisant qu'aucun titre n'en parle directement. L'écran dit toujours que ce sont des endroits à lire, pas des réponses.

Détail : [`reperes.json`](../../evaluation/resultats/reperes.json) et [`questions-reperes.json`](../../evaluation/questions-reperes.json).

## Une note basse annonce-t-elle un échec ?

Non, pas assez sûrement. L'idée était d'afficher « Ta question est peut-être trop générale » quand même le meilleur passage reçoit une note très basse. La règle était [écrite avant le calcul](protocole-pilote.md), qui porte sur les 128 questions déjà posées dont la réponse est dans l'article.

| Mesure | Résultat | Demandé |
|---|---|---|
| Avertissements justes | **4 sur 10** | 80 % |
| Échecs annoncés | **4 sur 40** | Un sur trois |

**Décision : aucun message n'est ajouté.** Il se tromperait plus souvent qu'il n'aiderait. Les notes disent quelque chose : un échec est noté plus bas qu'une réussite dans 69 % des comparaisons, contre 50 % au hasard. Mais des questions réussies ont des notes très basses, et `ppo-3`, qui échoue, reçoit l'une des plus hautes.

Détail : [`notes.json`](../../evaluation/resultats/notes.json).

## Ce que la recherche rate encore

Les sept échecs du pilote restent des échecs. Sept autres viennent des nouveaux articles :

| Question | Rang | Cause |
|---|---|---|
| `gw-5` | 47 | La bibliographie de cette revue n'a pas de titre. Aplomb ne la reconnaît pas, et des références occupent les premières places |
| `gw-6` | 59 | Même cause, et l'article parle de masses et de fréquences sans reprendre les mots de la question |
| `gw-1` | 82 | La valeur est au milieu d'une longue légende de figure |
| `gw-2` | 133 | La valeur est dans un tableau que la lecture ne comprend pas. Seule sa légende est cherchée |
| `adam-1` | 15 | Les réglages conseillés sont dans la légende d'un algorithme, pleine de symboles |
| `adam-5` | 6 | La réponse est répartie sur plusieurs expériences. Les passages qui présentent Adam passent devant |
| `vit-6` | 6 | L'encodeur classait un bon passage premier. La relecture lui préfère des passages plus généraux |

Six autres échecs viennent des articles choisis pour les bibliographies : `cgcnn-5`, `pulsar-1`, `pulsar-3`, `pulsar-6`, `gw170817-6` et `vqe-3`. Leurs rangs sont publiés, mais leurs causes n'ont pas été analysées une par une.

Dans l'article sur les ondes gravitationnelles, les titres des sections II à VII ne sont pas reconnus : presque tout l'article semble appartenir à l'introduction. Quatre questions sur six y échouent, contre trois sur dix-huit dans les trois autres.

Sur *Attention Is All You Need*, la question générale « Quels résultats la méthode obtient-elle, et par rapport à quelles autres méthodes ? » ramène toujours quatre passages hors sujet sur cinq. Les titres en laissaient deux, mais ce seul cas ne suffit pas à les garder. Une question qui nomme ce qu'elle cherche marche mieux.

## Refaire la mesure

```bash
uv run python -m evaluation.recherche --pdf DOSSIER_DES_PDF --models DOSSIER_DES_MODELES

# Les nouveaux articles, avec la recherche de l'application seulement
uv run python -m evaluation.recherche --only e5-small+relecture --questions evaluation/questions-nouveaux-articles.json \
  --pdf DOSSIER_DES_PDF --models DOSSIER_DES_MODELES

# Les scores par groupe et ceux de la validation, sans PDF ni modèle
uv run python -m evaluation.validation

# Les six repères de lecture, puis les notes basses
uv run python -m evaluation.reperes --pdf DOSSIER_DES_PDF --models DOSSIER_DES_MODELES
uv run python -m evaluation.notes --pdf DOSSIER_DES_PDF --models DOSSIER_DES_MODELES
```

Les PDF et les modèles ne sont pas dans le dépôt. Le script indique comment les nommer.
