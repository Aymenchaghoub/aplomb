# 08 · Arbitrages encore ouverts

> **Note du 24 décembre 2026.** Ce document reste le constat ou la proposition d'origine. Les arbitrages sur le niveau d'aide, les articles, le fournisseur et la conservation sont tranchés. Les points encore ouverts sont dans le [cadrage de la V1](../cadrage-v1.md). Voir aussi l'[ADR 0002](../adr/0002-recherche-francaise-par-encodeur-multilingue-local.md) (recherche en français), l'[ADR 0003](../adr/0003-stockage-sqlite-sans-base-vectorielle.md) (stockage), l'[ADR 0004](../adr/0004-controler-les-affirmations-par-type.md) (affirmations) et le [protocole du pilote](../evaluation/protocole-pilote.md).

## Cadrage déjà fixé

Le public prioritaire est l’étudiant qui lit un article de ML hors de sa spécialité. L’interface, les questions et l’accompagnement sont en français. Les articles et citations restent en anglais. Le pilote évalue dès le départ le passage du français vers les preuves en anglais. Preuve, absence de preuve et aide de lecture doivent être identifiables visuellement.

La V1 est locale, mono-utilisateur et limitée à un article à la fois. Aucun déploiement maintenant. Configuration par variables d’environnement, versions figées, données persistantes, contrôles de santé et images Docker construites en CI sont requis pour préparer la suite.

La cible est React + TypeScript + Vite + PDF.js, à confirmer par un prototype de surlignage. Streamlit valide le premier parcours et sera retiré une fois le nouveau parcours validé.

La CI cible comprend lint, types, tests unitaires et d’intégration, parcours de bout en bout sur un PDF fixe et construction Docker. Aucun test obligatoire ne dépend d’arXiv ni d’un LLM distant. La livraison inclut un README testé sur machine propre, l’architecture, les ADR, le protocole d’évaluation et les limites connues.

L’annotation pilote porte sur **3 articles et 15 questions**, dont des questions sans réponse. Les résultats sont exploratoires. Aucune refonte n’est engagée.

## Décisions utiles avant de lancer le pilote

| Question | Proposition à valider | Pourquoi elle compte |
|---|---|---|
| Quel niveau de départ viser chez les étudiants ? | Bases du ML acquises, vocabulaire du sous-domaine inconnu. Faire relire l’aide par des étudiants extérieurs au sujet. | Détermine le niveau des explications et les prérequis à expliciter. |
| Quelle connaissance autoriser dans l’aide de lecture ? | Commencer par un petit glossaire bilingue relu, avec attribution claire. Garder les connaissances générales du modèle hors des preuves. | Une analogie utile peut être prise à tort pour une affirmation des auteurs. |
| Quels articles et qui valide les preuves ? | Trois sous-domaines différents, cinq questions par article dont au moins une sans réponse. Un étudiant formule, un second lecteur vérifie l’extrait ou l’absence. | Évite d’écrire toutes les questions à partir de mots déjà visibles dans les réponses. |
| Faut-il autoriser un fournisseur facultatif ? | Conserver le fonctionnement local sans transfert externe par défaut. Si un fournisseur est retenu, définir les données admises, le consentement et un plafond de coût par essai. | Conditionne les modèles utilisables, les délais et la confidentialité. |
| Quelle durée de conservation appliquer aux traces du pilote ? | Fiches persistantes en local et durée explicite pour les traces. Séparer traces d’expériences et notes personnelles. | Conditionne la reprise de lecture, la rétention et le partage avec un enseignant. |

## Décisions à prendre après observation

- **Validation de la cible frontend.** Que faire si le prototype échoue sur les tableaux ou les passages multilignes ? Revoir la localisation, garder un renvoi explicite à la page et maintenir Streamlit en attendant la validation du parcours cible.
- **Recherche bilingue.** Les échecs viennent-ils surtout du vocabulaire, de la traduction ou de l’extraction ? Comparer la question française directe à une reformulation anglaise tracée. Réserver le choix du modèle aux résultats obtenus.
- **Tableaux et formules.** Le renvoi à la page est-il suffisant lorsque le texte perd sa structure ? Signaler l’incertitude jusqu’à validation de l’extracteur sur des cas annotés.
- **Suite scientifique.** Faut-il ensuite un corpus inédit plus large pour tester une hypothèse comparative ? Ne publier aucune hiérarchie générale de méthodes à partir des quinze cas.

Le [périmètre de la V1](05-recadrage-produit.md) est fixé. Le lancement du [plan de reprise](07-plan-de-reprise.md) reste soumis à une instruction distincte.
