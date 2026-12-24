# Contrôler séparément la position d'un passage et son soutien

Statut : accepté, 24 décembre 2026.

Un passage bien surligné peut ne pas justifier la phrase qui le cite : pendant l'audit, un modèle a attribué au Transformer le score de ByteNet, pourtant bien présent dans le texte. Aplomb fait donc deux contrôles distincts, jamais fusionnés en un score. La **position fiable** dit où se trouve le texte. Le **soutien** dit s'il justifie l'affirmation.

## Position fiable

Tous ces contrôles doivent passer. Aucun seuil de score.

1. L'empreinte du PDF affiché est celle du PDF importé.
2. La position vient de l'extraction, jamais d'une recherche de texte après coup. « 28.4 » apparaît trois fois dans *Attention Is All You Need*.
3. Le texte relu dans la zone surlignée est égal au passage, après la normalisation ci-dessous.
4. Pour une cellule de tableau, la ligne et l'en-tête de colonne sont aussi retrouvés.

Sinon la position est incertaine : la page s'ouvre avec un avertissement, sans surlignage.

## Normalisation avant comparaison

| Élément | Règle |
|---|---|
| Unicode | Forme NFC. Pas NFKC, qui change un exposant en chiffre ordinaire : 10² deviendrait 102. |
| Ligatures | Table explicite : ﬁ, ﬂ, ﬀ, ﬃ, ﬄ. |
| Espaces | Toute suite d'espaces ou de retours à la ligne devient un espace. |
| Césure de fin de ligne | Le trait d'union suivi d'un retour à la ligne est ignoré des deux côtés, uniquement entre deux lettres. |
| Chiffres, signes, unités | Aucune tolérance. |

La normalisation sert uniquement à comparer.

## Exposants et indices

La couche texte d'un PDF peut perdre un exposant : page 8 d'*Attention Is All You Need*, 10¹⁸ est extrait « 1018 ». Relire le même texte ne détecte pas cette erreur.

- Chaque passage garde deux textes : le **texte brut** extrait, jamais modifié, et le **texte restitué** affiché.
- Un nombre n'est restitué en puissance (« 10^18 ») que si la taille et la hauteur des caractères le montrent et que le contexte est clairement mathématique.
- Un appel de note ou tout cas ambigu n'est pas transformé. La position devient incertaine.

## Considered Options

- **Seuil de similarité** : rejeté. Il accepterait 23,75 pour 28,4 dans un long passage par ailleurs identique.
- **Recherche du texte dans le PDF au moment de l'affichage** : rejetée, elle confond les occurrences répétées.

## Consequences

- Les tableaux donneront souvent une position incertaine si leur structure n'est pas retrouvée. C'est voulu.
- Le contrôle du soutien est décrit dans l'ADR 0004.
