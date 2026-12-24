# 05 · Recadrage produit proposé

> **Note du 24 décembre 2026.** Ce document reste le constat ou la proposition d'origine. Ne s'appliquent plus : le parcours validé avec Streamlit, la reformulation anglaise, l'aide pédagogique générée et le mot « preuve » pour un passage sans affirmation. Voir le [cadrage de la V1](../cadrage-v1.md), l'[identité visuelle](../design/identite-visuelle.md), l'[ADR 0002](../adr/0002-recherche-francaise-par-encodeur-multilingue-local.md) (recherche en français) et l'[ADR 0004](../adr/0004-controler-les-affirmations-par-type.md) (affirmations).

**Aider un étudiant à lire un article de ML hors de sa spécialité et à distinguer ce que l’article établit de ce qui l’aide à comprendre.** L’étudiant interroge le texte en français, vérifie les passages en anglais et peut expliquer d’où vient sa conclusion.

Le cadrage du 24 décembre 2026 fixe la V1 locale et mono-utilisateur, un article à la fois. Aucun déploiement maintenant. Le parcours et les usages restent à valider. Aucun entretien étudiant n’a été réalisé.

## Situation de lecture

Un étudiant connaît les bases du ML et aborde un domaine nouveau. Il ne sait pas encore interpréter toutes les abréviations, différencier une méthode de référence de la méthode proposée ni repérer une limite du protocole. Son besoin immédiat est de pouvoir répondre à trois questions.

- Quel problème les auteurs posent-ils et comment le formulent-ils ?
- Quel résultat obtiennent-ils, dans quelles conditions, et où puis-je le vérifier ?
- Que signifie ce terme, et cette explication vient-elle des auteurs ou d’un apport pédagogique ?

L’unité de travail est une fiche de lecture liée à un article et à sa version. L’expérimentation sert à comprendre les échecs rencontrés en lecture. Les paramètres du moteur restent hors du parcours étudiant.

## Parcours à valider avec Streamlit

1. **Ouvrir.** Coller un ID ou une URL arXiv. Vérifier titre original, auteurs, version, nombre de pages et qualité de l’extraction. Refuser une discordance d’identité.
2. **Demander en français.** Poser une question libre ou choisir une intention, par exemple « Retrouver un résultat » ou « Comprendre un terme ». Conserver la question originale si le moteur utilise une reformulation anglaise.
3. **Lire la réponse et vérifier.** Afficher la reformulation en français, puis permettre d’ouvrir directement la page du PDF anglais. Conserver l’extrait exact, sans traduction silencieuse. Les références restent attachées à leur question.
4. **Approfondir.** Ouvrir à la demande une aide pédagogique distincte. Un concept expliqué ne devient jamais une conclusion de l’article. En cas de modèle indisponible, laisser les extraits consultables et afficher le problème technique.
5. **Revenir.** Réouvrir la fiche sans réindexer et retrouver le passage d’origine. Conserver la séparation entre deux articles.

## Trois présentations visuellement distinctes

| Bloc | Contenu et traitement | Critère de contrôle |
|---|---|---|
| **Preuve dans l’article** | Carte principale avec résultat en français, extrait original anglais en retrait, version, section, page et action « Ouvrir le passage ». | L’étudiant peut vérifier l’affirmation, la ligne, la colonne et les unités. |
| **Preuve non trouvée** | Encadré à part, libellé et pictogramme explicites. Indiquer l’information manquante et la portée de la recherche. Les passages voisins sont signalés comme pistes. | Aucun chiffre extrapolé. Une absence de preuve ne signifie ni résultat négatif ni quantité nulle. |
| **Aide de lecture** | Panneau repliable séparé, en français, identifié comme explication pédagogique. Conserver les termes techniques anglais utiles et attribuer toute autre source éventuelle. | Le lecteur sait ce qu’il peut attribuer aux auteurs. Ce bloc ne sert jamais de preuve pour une réponse. |

Le libellé, la position et la forme différencient les blocs, y compris sans couleur. En présence de preuves contradictoires, montrer les deux extraits et la divergence. En présence d’une panne, afficher un état technique spécifique. Une réponse partielle peut comporter une preuve sur un point et un manque sur un autre.

### Exemple à montrer pendant le pilote

Pour [Attention Is All You Need, v7](https://arxiv.org/abs/1706.03762v7), l’étudiant demande « Quel score obtient le grand Transformer en traduction anglais-allemand ? ». La fiche rattache **28,4 BLEU** à la ligne anglaise « Transformer (big) », colonne EN-DE du [tableau 2, page 8](https://arxiv.org/pdf/1706.03762v7#page=8). Le panneau d’aide explique BLEU en français. Une question sur l’eau consommée pendant l’entraînement déclenche une absence de preuve. Ce scénario est une cible produit.

## Périmètre et dimension expérimentale

**Pilote.** Un PDF anglais avec couche texte à la fois, bibliothèque locale, questions et interface en français, preuves en anglais, explication demandée explicitement. Retrouver les preuves indépendamment du LLM. Conserver la trace des passages et des erreurs. Streamlit sert à tester ce parcours. La cible **React + TypeScript + Vite + PDF.js** reste conditionnée à un prototype de surlignage. Retirer Streamlit uniquement après validation du nouveau parcours complet par les étudiants.

**Expérimentation.** Figer trois articles et quinze questions en français, dont des questions sans réponse. Comparer recherche lexicale, dense et hybride sur les mêmes passages. Examiner en priorité les échecs français → anglais, les fausses attributions de tableau et les confusions entre aide et preuve. Voir le [protocole](04-audit-rag.md). Les résultats seront exploratoires.

**À différer.** Synthèse multi-article, veille, moissonnage massif, comptes partagés, revue bibliographique automatisée et interprétation garantie des formules ou des figures. Une publication arXiv reste une source à lire de façon critique.

## Indices d’utilité à recueillir

Demander aux étudiants de localiser une preuve, de reformuler ses conditions puis de classer chaque élément présenté comme preuve, manque ou aide. Noter le temps jusqu’à la bonne page, les erreurs d’attribution et les moments où le français facilite ou gêne la lecture. Si l’explication est confondue avec un résultat de l’article, revoir sa présentation avant d’étendre le produit.


## Conditions de livraison de la V1

La V1 doit pouvoir être installée sur une machine propre et conserver les fiches après redémarrage. Les paramètres passent par variables d’environnement, les versions sont figées, les données persistantes et les états de santé vérifiables. La CI construit les images Docker et vérifie lint, types, tests unitaires, intégration et parcours de bout en bout sur PDF fixe. Aucun contrôle obligatoire ne dépend d’arXiv ni d’un LLM distant.

Le prototype devra montrer qu’un clic depuis une preuve ouvre la bonne version, rejoint la page et surligne le bon extrait anglais, y compris quand une phrase passe à la ligne. Documenter le parcours dans un README réellement testé sur machine propre, avec architecture, décisions techniques (ADR), protocole d’évaluation et limites connues. Ces exigences préparent un futur déploiement, sans le déclencher.
