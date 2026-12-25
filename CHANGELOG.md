# Notes de version

## 1.0.0, en préparation

Première version d'Aplomb. Elle n'est pas encore publiée : aucun tag n'existe.

### Ce qu'elle fait

- **Importer un article arXiv** par son identifiant ou son lien, dans une version précise. Aplomb vérifie que le PDF reçu est le bon.
- **Lire** le PDF, avec le plan de l'article et la reprise à la dernière page lue.
- **Savoir par où commencer.** Six questions fixes montrent les sections où lire, d'après les titres de l'article. Quand aucun titre ne convient, Aplomb le dit et revient à la recherche.
- **Chercher en français** dans un article en anglais, et voir les passages proches entourés sur la vraie page.
- **Retrouver un chiffre** dans le texte et les tableaux lus.
- **Copier** un passage avec sa page et sa référence APA.

Tout tourne sur ta machine, sans compte. Une fois l'article et les modèles téléchargés, aucune connexion n'est nécessaire.

### Limites connues

| Sujet | Mesure |
|---|---|
| Recherche, questions vues une seule fois | Un bon passage parmi les cinq premiers pour **52 questions sur 65**, dans 11 articles. Une question sur cinq échoue |
| Parmi elles, 24 questions dont une personne a jugé un passage affiché | Un passage qui répond au moins en partie : **17 sur 24**. Un passage qui répond vraiment : **au moins 10 sur 24**. Le reste n'est pas jugé, voir plus bas |
| Recherche, questions de réglage | 17 sur 24, dans 3 articles. À part, car elles ont servi à essayer des réglages |
| Écart entre articles | De 2 questions sur 6 à 6 sur 6 selon l'article |
| Six questions de départ | Bon endroit proposé dans 32 cas sur 39, dans 8 articles : 29 par les titres, 3 par le retour à la recherche. Pour les limites de l'article, 4 sur 6 |
| Rédaction, désactivée | 1 réponse sur 12 jugée utile et bien appuyée, pour un seuil fixé à 8 |

- Les questions et les annotations viennent d'agents d'IA. **Une seule personne**, l'auteur du projet, a jugé 31 passages de 24 questions. Tout le reste est **provisoire** : les 41 autres questions vues une seule fois, les questions de réglage et les six questions de départ. Aucun étudiant n'a été observé.
- Sur les 120 passages affichés pour ces 24 questions, 96 n'ont pas été jugés. Une question sans bon passage jugé est donc « non jugée », pas « ratée » : 7 au sens large, 14 au sens strict.
- Une question trop générale peut ramener des passages hors sujet, sans avertissement. Un message fondé sur les notes a été essayé, et n'était pas fiable.
- Une bibliographie sans titre n'est pas reconnue : ses références peuvent prendre la place de bons passages. Deux essais de correction ont échoué.
- Certains titres de section ne sont pas reconnus, notamment dans les revues qui les impriment comme le texte.
- Un tableau sans filets ou à la structure ambiguë n'est pas interprété. Les formules et les figures ne sont pas cherchées.
- Un article déjà importé garde sa lecture d'origine. Pour profiter d'une correction de lecture, supprime-le puis importe-le de nouveau. La dernière page lue et tes questions sur cet article sont alors effacées.
- Essayé seulement sous Linux, avec 32 Go de mémoire.

Le détail, échecs compris, est dans les [résultats de la recherche](docs/evaluation/resultats-recherche.md) et de [la rédaction](docs/evaluation/resultats-redaction.md).

### Suite prévue

- **Rédaction d'une réponse.** Elle existe, mais reste désactivée et expérimentale : l'essai a échoué. Elle ne sera activée par défaut qu'après une nouvelle mesure réussie, sur de nouvelles questions.
- Validation des autres annotations, si possible par une seconde personne, puis essai avec un étudiant.
- Relire un article déjà importé sans perdre ses questions ni sa dernière page lue ([#80](https://github.com/Aymenchaghoub/aplomb/issues/80)).
- Lecture des bibliographies sans titre et des titres de section des revues.
