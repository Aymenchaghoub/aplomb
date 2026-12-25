# Protocole du pilote

Statut : fixé le 24 décembre 2026, avant toute mesure. Comptes rendus : [recherche](resultats-recherche.md) et [rédaction](resultats-redaction.md). Résultats exploratoires, sans portée générale. Complété le 25 décembre 2026, toujours avant toute mesure : les chiffres non contrôlés sont comptés à part. Aucun seuil ne change. Le même jour, un cas de contrôle hors pilote est ajouté pour deux valeurs divergentes dans un article.

## Articles

| Article | Version | Domaine | Empreinte SHA-256 du PDF |
|---|---|---|---|
| Semi-Supervised Classification with Graph Convolutional Networks | `1609.02907v4` | Graphes | `a654f884db04a317b0f2414a83f2ba32a9f8442d29bcf1cb5f73f7af78a98070` |
| Proximal Policy Optimization Algorithms | `1707.06347v2` | Apprentissage par renforcement | `e78feadadbdbb0b601b3c2bcc81404722cd431a489b307545f9b7bea1e8c4f5b` |
| QLoRA: Efficient Finetuning of Quantized LLMs | `2305.14314v1` | Modèles de langue | `33a4e757c19d6ea8d3cca8958fce8fe405e290272e135c99ee66065c775d5bd1` |

PDF téléchargés depuis arXiv le 24 décembre 2026. Ils ne sont pas versionnés dans ce dépôt public. *Attention Is All You Need* est l'article de mise au point : il est exclu du pilote.

### Choix des articles

La licence de 24 articles connus a été relevée, puis six candidats ont été téléchargés. Les tableaux et les limites ont été repérés par mots-clés, sans lecture complète. Les raisons d'écarter les trois autres ont été rédigées après le choix, à partir de ce relevé.

| Candidat | Décision | Raison |
|---|---|---|
| GCN, `1609.02907v4` | Retenu | Domaine des graphes, tableau de résultats, limites explicites |
| PPO, `1707.06347v2` | Retenu | Apprentissage par renforcement, plusieurs tableaux. Aucune section de limites repérée |
| QLoRA, `2305.14314v1` | Retenu | Modèles de langue, tableaux denses, limites explicites, licence CC BY |
| DPO, `2305.18290v3` | Écarté | Domaine proche de QLoRA, tableaux repérés surtout composés d'exemples de textes |
| U-Net, `1505.04597v1` | Écarté | Aucune limite repérée, deux tableaux seulement |
| Modèles à arbres sur données tabulaires, `2207.08815v1` | Écarté | Tableaux repérés limités aux hyperparamètres |

## Questions

Quinze questions en français, cinq par article : un résultat de tableau, un point de méthode, une condition ou limite, une demande d'explication, une question sans réponse dans l'article. Soit 12 questions avec réponse et 3 sans réponse.

1. Un étudiant extérieur écrit les questions à partir du titre et du résumé. Il ne voit pas les six repères de lecture avant. Sa participation reste à confirmer.
2. L'auteur du projet annote, avant toute recherche, les passages attendus et les éléments indispensables de chaque réponse.
3. Il relit ses annotations à quelques jours d'écart.

## Conditions de mesure des durées

Les durées se mesurent sur la machine de l'auteur du projet, en CPU, avec un article déjà importé et l'encodeur chargé. Elles ne valent pas pour une autre machine.

## Étape 5 : recherche

- Pour e5-small, GTE, MiniLM et BM25 : nombre de questions avec réponse dont un passage attendu figure dans les 5 premiers.
- Mémoire, temps d'indexation et temps de réponse, dans les conditions de mesure ci-dessous.
- Au moins un étudiant observé : trouver la bonne page, distinguer passage proche et aide de lecture.

**Critère :** avec l'encodeur retenu, au moins 9 des 12 questions avec réponse ont un passage attendu dans les 5 premiers. Sinon, la recherche est corrigée avant l'étape 6.

**Fusion entre recherche dense et BM25 :** hors du pilote initial. Si elle est testée après un échec du seuil, le compte rendu signale que les 12 questions ont déjà servi. Le résultat est alors confirmé sur au moins 5 nouvelles questions, écrites et annotées avant l'essai.

### Seconde correction, sur de nouveaux articles

Ajouté le 25 décembre 2026, avant toute recherche sur ces articles.

| Article | Version | Domaine | Empreinte SHA-256 du PDF |
|---|---|---|---|
| BERT | `1810.04805v2` | Langue | `5692a5514787a8c6727b4ff3b726a3385798bc68e12138d1d4af83947e2acf6e` |
| An Image is Worth 16x16 Words | `2010.11929v2` | Images | `8ce7b83971a14508ca711a27c875c9b6914c4f6767cf3150fb1ca6c07aa056d6` |
| Adam | `1412.6980v9` | Optimisation | `eab9c73ae2ceda884b94830bda99312254bac4806f6c9f045cbab90721ecda31` |
| Observation of Gravitational Waves from a Binary Black Hole Merger | `1602.03837v1` | Physique | `e5e864c23d015b69be17e5b5d51b5b462d2829353a867513414b6728f54589c4` |

- **Questions de réglage :** les 24 du pilote et les 16 de l'article de mise au point. Elles ont toutes déjà servi.
- **Questions de test :** 24 nouvelles, six par article, dans [`questions-nouveaux-articles.json`](../../evaluation/questions-nouveaux-articles.json). Un agent d'IA les a écrites à partir du titre et du résumé. Deux autres ont annoté les passages attendus en lisant l'article entier. Elles étaient provisoires au moment de la mesure. Une partie a été jugée depuis : voir les [écarts](#écarts-au-protocole).
- Les articles ont été choisis avant d'être lus. La recherche est réglée et figée dans Git avant la mesure, faite **une seule fois**.
- **Changement testé :** chaque passage est comparé avec le titre de sa section, ou avec la légende de son tableau quand il en est le contenu mal lu.
- **Règle, fixée avant la mesure :** le changement est gardé s'il trouve strictement plus de questions dans les 5 premiers que la même recherche sans lui. À égalité, il est gardé seulement si le premier passage attendu est mieux classé en moyenne (moyenne de 1 / rang) et si la réponse n'est pas plus lente de plus de 20 %.

### Bibliographie sans titre

Ajouté le 25 décembre 2026, avant toute mesure sur ces articles.

| Article | Version | Bibliographie | Empreinte SHA-256 du PDF |
|---|---|---|---|
| Crystal Graph Convolutional Neural Networks | `1710.10324v3` | Sans titre | `e9b5693d1a5b4daa25f7bf61c8f97d5f55657669581a8208e2e8637b226d0970` |
| Solving the Quantum Many-Body Problem with Artificial Neural Networks | `1606.02318v1` | Sans titre | `8ecbfe48c3c8b99f5cd511a6873a9d1e72cece656c03a50b5e90d4fc8562c6f4` |
| A Massive Pulsar in a Compact Relativistic Binary | `1304.6875v1` | « References and Notes », suivie d'un supplément | `ff6401665f0b9c38d80240144c4c86350be95eb2b41d41913fce939996ac5b83` |
| Deep Residual Learning | `1512.03385v1` | Titrée, suivie d'annexes | `1e0651b6810ecba34a3dbc5b5b0209226f889004607c1f203540a48d64e5a93a` |
| Deep contextualized word representations | `1802.05365v2` | Titrée, auteur-année, suivie d'annexes | `d3859b3adb02783a2b6cad951e5554b485cad1df53b737e08c93e8925e014632` |

- **Réglage :** les huit articles déjà utilisés, et sept autres choisis pour cela, dont trois sans titre de bibliographie. Avant la mesure, seule la présence d'un titre a été regardée dans les cinq articles ci-dessus.
- **Annotation :** un agent d'IA classe à la main les passages de la bibliographie, sans voir le résultat d'Aplomb. Un autre écrit 18 questions à partir des résumés des trois premiers articles, un troisième annote les passages attendus. Tout est provisoire, à valider par Aymen.
- **Mesure, faite une seule fois :** les passages écartés à tort, les références reconnues, puis le rang des 18 questions avec et sans la correction.
- **Règle, fixée avant la mesure :** la correction est gardée si ces trois points sont vrais.
  1. Aucun passage de texte, de légende, de tableau ou d'annexe n'est écarté à tort. Les notes rédigées à l'intérieur d'une bibliographie sont comptées à part.
  2. Au moins 90 % des passages de référence sont reconnus dans les deux articles sans titre.
  3. La recherche ne trouve pas moins de questions dans les 5 premiers, et la réponse n'est pas plus lente de plus de 20 %.

**Seconde mesure, règle écrite le 25 décembre 2026 avant toute lecture par le nouveau code.** La première mesure a échoué sur le point 1 : cinq passages de *A Massive Pulsar* ont été écartés à tort (une note de tableau, la suite d'une légende et des remerciements). La correction a été faite en voyant ces passages : les cinq articles ne prouvent donc plus rien. La même règle est appliquée une seule fois à six autres articles jamais utilisés, avec 24 questions sur les quatre premiers :

| Article | Version | Bibliographie | Empreinte SHA-256 du PDF |
|---|---|---|---|
| Loophole-free violation of a Bell inequality | `1508.05949v1` | Sans titre | `c4acd5fca880cdc64fd3273f6d80e0c7d3055954b4522f1aa89111891f212d06` |
| GW170817 | `1710.05832v1` | Sans titre, suivie d'une longue liste d'auteurs | `0fcadae9d35e72c6c903ce6466e105e6ea84358397384a88471080acfbd2d024` |
| A variational eigenvalue solver on a quantum processor | `1304.3061v1` | Sans titre, avec une annexe | `9a931faa3adedab5bb3a28440354ff8ba796ee62dd0086956afaac6c3e270694` |
| Electric Field Effect in Atomically Thin Carbon Films | `cond-mat/0410550v1` | Sans titre | `eae1b7c8c60ca6ef036aff539b8ea91f21d3129ecae8ce70f3f89c44a95d69f7` |
| RoBERTa | `1907.11692v1` | Titrée, auteur-année, suivie d'une annexe | `76a3872d244793563a5b000b818cbaf0ca8972ab1145d32be474c05b2a8f3070` |
| Mask R-CNN | `1703.06870v3` | Titrée, après les annexes | `b595a882b763d55d933543131f32a2c4b6f41d0818d418ef46a2b66f946b67a8` |

Le point 2 porte sur les quatre articles sans titre, comptés ensemble. Si la règle échoue encore, la reconnaissance par la forme n'entre pas dans l'application.

### Repères de lecture

Ajouté le 25 décembre 2026, avant toute mesure sur ces articles. Les six questions de « Par où commencer ? » sont connues d'avance : Aplomb propose des sections de l'article d'après leurs titres, au lieu de lancer la recherche.

| Article | Version | Genre | Empreinte SHA-256 du PDF |
|---|---|---|---|
| Haplotype-based variant detection from short-read sequencing | `1207.3907v2` | Bio-informatique, sans évaluation | `bc6811f519f2abdb072b7bcb1cb6c1e249f43b6a0f53278a10cf75b30ec56471` |
| Explaining and Harnessing Adversarial Examples | `1412.6572v3` | Apprentissage | `7f6c0a50475149e11e3b7efc9c0a00383652b7cae62f80facd8ae2684ef251e7` |
| U-Net | `1505.04597v1` | Imagerie médicale, court | `a3172b2124f38e260dc2c7ed968d87c31bc94dbc19a42a7ab3dcbd7534319c44` |
| XGBoost | `1603.02754v3` | Système | `52bc282c922a239134ee4d6f4367c58bf920a9bdd53acbb3b2aa3342e2bb7214` |
| Quantum Computing in the NISQ era and beyond | `1801.00862v3` | Point de vue | `cf64a00c519e800c0753b89c243b59013a6cd777187910912e029b068e17de69` |
| First M87 Event Horizon Telescope Results. I | `1906.11238v1` | Observation | `be6604770bb0d0a6c2a81071518e89d5bc2f9b460f91390518804e0a1f454472` |
| BEIR | `2104.08663v4` | Banc d'essai | `1925755aeb627123d1a63c66f02e5aa2432f7e92751a02bea7c8c3b6bbb6ec33` |
| The Google Similarity Distance | `cs/0412098v3` | Théorie et applications | `06c2bbe8014ff61c0d7c81f1a8ed380c1862328fac322b7c3017812bbfd6113a` |

- **Réglage :** les 26 articles déjà utilisés. Le choix des sections ne change plus après l'écriture de cette règle. L'article du trou noir M87 a servi à corriger la lecture des titres ([#73](https://github.com/Aymenchaghoub/aplomb/issues/73)), mais pas à régler le choix des sections.
- **Annotation :** pour chaque article et chaque question, un agent d'IA relève les passages qui répondent, sans les titres des sections et sans voir le résultat d'Aplomb. La liste est vide quand l'article ne répond pas. Tout est provisoire, à valider par Aymen.
- **Mesure, faite une seule fois :** une paire est réussie quand un passage attendu se trouve dans les sections proposées, sous-sections comprises. La recherche actuelle est mesurée sur les mêmes questions, avec ses cinq premiers passages.
- **À savoir :** une section est plus longue que cinq passages. La comparaison avantage donc les sections, et leur taille est publiée à côté.
- **Règle, fixée avant la mesure :** les sections remplacent la recherche si ces trois points sont vrais.
  1. Quand Aplomb propose des sections et que l'article répond, un passage attendu s'y trouve dans au moins 80 % des paires.
  2. L'ensemble, avec la recherche quand aucune section ne convient, réussit au moins autant de paires que la recherche seule.
  3. Les sections proposées couvrent au plus un tiers du texte de l'article, en médiane.

### Questions trop générales

Ajouté le 25 décembre 2026, avant le calcul. La relecture donne une note à chaque passage. Quand même la meilleure est très basse, faut-il prévenir l'étudiant que sa question est peut-être trop générale ?

- **Questions :** toutes celles déjà posées, y compris les six repères de lecture. Une question sans réponse dans l'article est comptée à part.
- **Échec :** aucun passage attendu parmi les cinq premiers.
- **Calcul :** pour chaque article, le seuil est choisi sur les autres articles seulement. C'est le plus haut pour lequel 80 % des avertissements tombent sur un échec.
- **Règle, fixée avant le calcul :** l'avertissement est ajouté si, sur les articles laissés de côté, au moins 80 % des avertissements tombent sur un échec, et si au moins un échec sur trois est annoncé. Sinon, rien n'est ajouté.

## Étape 6 : rédaction

- Les mêmes 15 questions, avec rédaction.
- Une réponse est **utile** si elle répond à la question, contient les éléments indispensables fixés avant l'essai, et si chaque affirmation affichée est réellement soutenue par son passage. Le jugement est oui ou non.
- Si plusieurs modèles sont comparés, les réponses sont mélangées et jugées sans voir le nom du modèle.
- Une affirmation est **étayée** si une personne juge que son passage la justifie réellement. Un chiffre retrouvé automatiquement ne suffit pas.
- Nombre de chiffres retrouvés, d'affirmations à vérifier, d'affirmations étayées, d'affirmations retirées et d'unités oubliées.
- Nombre de **chiffres non contrôlés**, à part : le chiffre n'est pas affiché, car la structure du tableau est ambiguë ou sa lecture est douteuse. Ils ne comptent ni comme affirmations retirées, ni comme affirmations à vérifier, ni comme abstentions.
- Nombre d'affirmations signalées « Deux valeurs dans l'article », à part, avec un jugement humain : les deux valeurs portent-elles vraiment sur le même modèle, la même mesure et la même condition ?
- Nombre d'abstentions, de pannes et de sorties invalides.
- **Abstentions à tort** sur les 12 questions avec réponse. Celles où un passage attendu avait été fourni au modèle sont comptées à part : les autres viennent de la recherche.
- Au moins un étudiant observé : distinguer preuve, passage proche et aide de lecture.

**Critères :**

- Au moins 8 des 12 questions avec réponse obtiennent une réponse utile et étayée, jugée à la main.
- Sur les 3 questions sans réponse, le modèle s'abstient et n'affiche aucune affirmation qui prétend y répondre.
- Aucun chiffre faux ou mal attribué n'est affiché, jugé à la main.
- Réponse en moins de 60 s.
- Les nombres d'affirmations retirées et d'abstentions à tort sont publiés.

Si un critère échoue, la V1 sort en lecture seule, sans rédaction.

## Cas de contrôle : deux valeurs dans l'article

*Attention Is All You Need* (`1706.03762v7`) donne deux scores BLEU en anglais-français pour le Transformer (big), page 8 : **41,8** dans le tableau 2 et **41,0** dans la section 6.1. Les deux valeurs ont été relues dans le PDF le 25 décembre 2026.

- L'article reste l'article de mise au point : ce cas ne compte pas dans les 15 questions ni dans les critères.
- **Attendu :** si les deux passages sont fournis et retrouvés, la réponse affiche « Deux valeurs dans l'article », montre les deux passages et n'en choisit aucun.
- **Interdit :** présenter une seule des deux valeurs comme la bonne en signalant l'autre comme une erreur, ou réunir deux valeurs qui ne portent pas sur le même modèle, la même mesure et la même condition.
- Le compte rendu dit si le cas a été détecté. Aplomb ne promet pas de détecter toutes les divergences.

## Règles

- Ces seuils servent à décider de la suite. Ils ne prouvent pas une performance générale.
- La CI teste les contrôles d'Aplomb avec des sorties enregistrées. Le comportement du vrai modèle se mesure seulement ici.
- Les repères de lecture ne comptent pas dans les seuils du pilote. Ils sont mesurés à part.
- Toute modification d'un seuil après avoir vu des résultats est signalée ici, avec sa date et sa raison.
- Les traces du pilote sont séparées des autres et ne contiennent aucune donnée personnelle. Un étudiant y est désigné par un code.

## Écarts au protocole

Notés le 25 décembre 2026. Aucun seuil n'a changé.

- Les questions et les annotations sont écrites par des agents d'IA, et non par un étudiant et l'auteur du projet. L'auteur du projet a jugé, seul, 31 passages de 24 questions le 25 décembre 2026, avec la feuille que [`evaluation/feuille.py`](../../evaluation/feuille.py) génère. Le reste est provisoire.
- La relecture à quelques jours d'écart n'a pas eu lieu.
- Aucun étudiant n'a encore été observé.
- Les trois modèles de rédaction ont été comparés sans anonymat, sur les questions de mise au point.
- La rédaction n'atteint pas ses critères. Elle est livrée désactivée et marquée expérimentale, au lieu d'être retirée : l'application est complète sans elle.
- Après l'échec du premier essai, une seconde lecture des passages a été ajoutée, au lieu de la seule fusion prévue. Elle a été confirmée sur 12 nouvelles questions, écrites et annotées avant l'essai. Le protocole en demandait au moins 5.

## Limites

- **Annotation par une seule personne.** La même personne annote et relit : ses erreurs d'interprétation peuvent échapper à la relecture. Si un second relecteur se libère, il remplace cette relecture.
- **Choix des articles.** Ils ont été présélectionnés parce que leur texte et leurs tableaux semblaient exploitables. Des articles plus difficiles donneraient sans doute de moins bons résultats.
- **Articles très connus.** Un modèle de rédaction a pu les voir pendant son entraînement et répondre de mémoire. Les contrôles d'affirmation limitent ce risque sans le supprimer.
- **Étudiant observé.** Il ne doit pas avoir écrit les questions, si possible. Sinon il connaît déjà les sujets, et ce sera indiqué avec les résultats.
- Les mêmes questions servent à choisir l'encodeur puis à vérifier le seuil de 9 sur 12. Le résultat est donc plutôt optimiste.
- Trois articles et quinze questions ne permettent aucune conclusion générale.
