# Chercher en français avec un encodeur multilingue local

Statut : accepté, 24 décembre 2026. `multilingual-e5-small` est l'encodeur provisoire de l'étape 4. Le choix final se fait au pilote.

Les questions sont en français et les articles en anglais. La lecture doit fonctionner sans LLM et sans réseau. La recherche compare donc directement la question française aux passages anglais avec un encodeur multilingue exécuté localement, sans traduire la question.

## Considered Options

- **Traduire la question avec un LLM** : rejeté pour la V1. La recherche dépendrait du LLM, et une mauvaise traduction serait difficile à repérer.
- **Garder MiniLM, prévu pour l'anglais** : conservé comme point de comparaison seulement. Son seul essai en français a réussi grâce à « P100 », identique dans les deux langues.
- **BM25 seul** : conservé comme point de comparaison. Il ne relie pas « échauffement » à « warmup ».
- **Fusionner recherche dense et BM25** : hors du pilote initial. À tester seulement si le seuil de l'étape 5 n'est pas atteint, selon le [protocole](../evaluation/protocole-pilote.md).

## Choix du modèle

| | `intfloat/multilingual-e5-small` | `Alibaba-NLP/gte-multilingual-base` |
|---|---|---|
| Révision figée | `614241f622f53c4eeff9890bdc4f31cfecc418b3` | `6dde5e2ebcac02a5459a3cf310346901fa1dc8ff` |
| Licence | MIT | Apache 2.0 |
| Limite | 512 tokens | 8 192 tokens |
| Préfixes | `query: ` et `passage: ` | Aucun repéré dans la fiche |
| Dimension, poids | 384, 471 Mo | 768, 611 Mo |

GTE s'utilise avec `transformers >= 5.18`, sans `trust_remote_code`. Activer du code distant demande un accord explicite.

Les deux modèles sont comparés sur les mêmes passages, tous sous 512 tokens préfixe compris. Mesurer aussi, sur la machine cible, la mémoire, le temps d'indexation et le temps de réponse.

Règle de choix : garder e5-small, sauf si GTE place un passage attendu dans les 5 premiers pour au moins 2 questions de plus. C'est un choix pratique sur un petit échantillon, pas une preuve de supériorité.

## Consequences

- L'application télécharge l'encodeur une seule fois, quand le lecteur le demande, à sa révision figée. La taille et la source sont annoncées avant. Chaque fichier est comparé à une empreinte SHA-256 écrite dans le code, à la réception puis au chargement. Ensuite, la recherche marche sans réseau. Sans l'encodeur, l'import et la lecture restent possibles.
- L'encodeur tourne avec `onnxruntime` et `tokenizers`, à partir du fichier ONNX publié par l'auteur du modèle dans la même révision. PyTorch et `transformers` ne sont plus nécessaires.
- Changer d'encodeur impose de reconstruire tous les index.
- La taille des passages se vérifie avec le tokenizer de l'encodeur, préfixe compris. Un texte trop long est partagé en plusieurs textes, jamais coupé. Un tableau est comparé par sa légende, puis par sa légende suivie de ses lignes. Pendant l'audit, 22 passages sur 23 dépassaient la limite de MiniLM et étaient tronqués en silence.
- Les références, les liens, les formules isolées et les étiquettes de figure ne sont pas proposés par la recherche. Ils restent lisibles dans le PDF.

## Mesures

Relevées le 25 décembre 2026 sur un AMD Ryzen 7 7735U, en CPU, avec des articles déjà importés. Elles ne valent pas pour une autre machine et ne disent rien de la qualité de la recherche, jugée au [pilote](../evaluation/protocole-pilote.md).

| Mesure | Valeur |
|---|---|
| Chargement de l'encodeur | 2 à 4 s |
| Indexation de QLoRA (187 textes) | 6 s |
| Calcul d'une question, encodeur chargé | 7 ms |
| Mémoire du processus au repos | environ 870 Mo |
| Mémoire maximale | environ 1 160 Mo |
