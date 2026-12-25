# Aplomb

Aplomb aide un étudiant à lire un article de ML hors de sa spécialité. Il distingue ce que l'article établit de ce qui aide à le comprendre.

## Language

### Article et passages

**Article**:
Une publication arXiv dans une version précise. Deux versions du même identifiant sont deux articles distincts.
_Avoid_: Papier, document

**Passage**:
Une portion continue du texte original anglais d'un **Article**, rattachée à sa page.
_Avoid_: Chunk, source, extrait

**Passage proche**:
Un **Passage** renvoyé par la recherche pour une question. Rien ne dit qu'il y répond.
_Avoid_: Preuve, résultat, source

**Recherche vide**:
Une recherche qui ne renvoie aucun **Passage**. Elle s'affiche « Aucun passage trouvé ».
_Avoid_: Preuve non trouvée

**Endroit**:
Une place où l'**Article** imprime un nombre cherché par le lecteur, dans une phrase ou une case de tableau. Une lecture douteuse est signalée et n'est pas encadrée.
_Avoid_: Preuve, occurrence

**Prépublication**:
Un texte diffusé par ses auteurs sans que cette diffusion prouve une relecture par des pairs.
_Avoid_: Article publié, article validé

**Fiche d'identité**:
Les faits connus sur un **Article**, chacun avec sa source et sa date de consultation. Elle ne juge pas sa fiabilité.
_Avoid_: Score, évaluation

### Réponse

**Affirmation**:
Une phrase en français de la réponse rédigée, qui énonce un seul fait attribué à l'**Article**.
_Avoid_: Résultat, conclusion

**Preuve**:
Un **Passage** relié à une **Affirmation**. Sans **Affirmation**, il n'y a pas de **Preuve**.
_Avoid_: Source, citation, passage proche

**Chiffre retrouvé**:
Le statut d'une **Affirmation** dont le chiffre figure bien dans la cellule ou le **Passage** cité. Seule la valeur compte : « huit », « eight » et « 8 » sont équivalents. Dans un **Passage**, il ne dit pas que le chiffre est attribué au bon modèle ou à la bonne condition. Dans un tableau, il exige une **Structure reconnue**, mais reste possible avec une **Position incertaine**. Une **Lecture douteuse** l'exclut toujours.
_Avoid_: Chiffre vérifié, affirmation étayée

**Chiffre non contrôlé**:
Un chiffre rédigé que la **Structure ambiguë** du tableau ou une **Lecture douteuse** empêche de contrôler. Il n'est pas affiché : l'étudiant est invité à le lire lui-même dans le tableau ou dans le **Passage**. Il est compté à part.
_Avoid_: Affirmation retirée, affirmation à vérifier, preuve non trouvée

**Deux valeurs dans l'article**:
Le statut d'une **Affirmation** dont le chiffre est retrouvé, mais dont l'**Article** donne ailleurs une autre valeur pour le même modèle, la même mesure et la même condition. Les deux **Passages** sont montrés, sans choisir. Son absence ne prouve pas qu'il n'y a aucune divergence.
_Avoid_: Contradiction, erreur de l'article

**Provenance**:
Les repères en texte d'une **Affirmation** : ligne, mesure, condition, tableau ou section, page. Un repère inconnu est omis.
_Avoid_: Source, métadonnées

**Affirmation à vérifier**:
Une **Affirmation** sans nombre reconnu, dont seule l'existence du **Passage** cité est contrôlée. « Un », « une », « a », « an » et « one » ne comptent pas comme des nombres, sauf devant une unité de mesure reconnue.
_Avoid_: Affirmation douteuse

**Affirmation étayée**:
Une **Affirmation** dont une personne a jugé, pendant le **Pilote**, que sa **Preuve** la justifie réellement. Ce terme n'est jamais affiché à l'étudiant.
_Avoid_: Affirmation vérifiée, chiffre retrouvé

**Affirmation retirée**:
Une **Affirmation** rédigée puis écartée parce qu'un contrôle automatique a échoué. Elle ne dit rien de ce que contient l'**Article**.
_Avoid_: Preuve non trouvée, hallucination

**Abstention**:
La déclaration, par la **Rédaction**, qu'aucun **Passage** fourni ne répond à la question ou à une de ses parties.
_Avoid_: Refus, réponse vide

**Preuve non trouvée**:
L'état affiché après une **Abstention**, et seulement dans ce cas. Il ne signifie ni nul, ni faux.
_Avoid_: Absence, recherche vide, affirmation retirée

**Panne de rédaction**:
L'absence de réponse exploitable de la **Rédaction** : aucune réponse ou une sortie invalide.
_Avoid_: Abstention, preuve non trouvée

**Rédaction**:
La production par un modèle d'une réponse en français à partir des **Passages** trouvés. La lecture fonctionne sans elle.
_Avoid_: Génération, chat

### Vérification

**Position fiable**:
L'emplacement vérifié d'un **Passage** dans le PDF de l'**Article**. Elle prouve où se trouve le texte, pas ce qu'il démontre.
_Avoid_: Score de confiance, preuve vérifiée

**Texte brut**:
Le texte d'un **Passage** tel qu'extrait du PDF, jamais modifié.
_Avoid_: Texte original

**Texte restitué**:
Le texte affiché d'un **Passage**, où les exposants clairement mathématiques sont rétablis.
_Avoid_: Texte corrigé

**Position incertaine**:
Un emplacement qui ne peut pas être surligné avec assurance : seule la page est ouverte, avec un avertissement. Elle ne dit rien contre la structure d'un tableau.
_Avoid_: Position approximative

**Structure reconnue**:
La ligne, la colonne et le groupe d'en-têtes d'une cellule, quand ils sont retrouvés sans ambiguïté.
_Avoid_: Position fiable

**Structure ambiguë**:
L'état d'une cellule dont la ligne, la colonne ou le groupe d'en-têtes est incertain, par exemple une valeur centrée sous plusieurs colonnes. Sa position est alors toujours une **Position incertaine**.
_Avoid_: Position incertaine

**Lecture douteuse**:
L'état d'un chiffre extrait dont on ne sait pas quels caractères appartiennent au nombre, par exemple quand un appel de note lui est collé. Un nombre à deux décimales lu clairement n'est pas dans ce cas. Sa position est alors une **Position incertaine**.
_Avoid_: Structure ambiguë, erreur d'extraction

**Soutien**:
Le fait qu'une **Preuve** justifie réellement son **Affirmation**. Il s'établit séparément de la **Position fiable**.
_Avoid_: Fidélité, pertinence

### Aide

**Aide de lecture**:
Une explication en français, extérieure à l'**Article**, qui n'est jamais une **Preuve**.
_Avoid_: Réponse, explication de l'article

**Terme défini**:
Un terme de ML anglais accompagné de son équivalent français et d'une définition relue qui cite sa source.
_Avoid_: Mot-clé, concept

**Repère de lecture**:
Une des six questions fixes proposées pour aborder un **Article**. Elle mène à des sections de l'article choisies d'après leurs titres, ou à des **Passages proches** quand aucun titre ne convient. Jamais à une réponse toute faite.
_Avoid_: Résumé, question suggérée

### Interface

**Bibliothèque**:
Les **Articles** importés, présentés comme une pile vue par la tranche.
_Avoid_: Collection, historique

**Marque-page**:
La dernière page lue d'un **Article**.
_Avoid_: Favori, signet

**Fil**:
Le trait qui relie une **Affirmation** choisie à l'endroit de sa **Preuve** : continu pour un **Chiffre retrouvé**, en tirets pour une **Affirmation à vérifier**. Il longe un rail et ne traverse pas le texte.
_Avoid_: Flèche, lien

**Plomb**:
Le poids au bout du **Fil**. Posé, il garantit un emplacement. Vide, il signale une **Preuve non trouvée**.
_Avoid_: Coche, validation

### Évaluation

**Pilote**:
L'essai exploratoire sur trois **Articles** et quinze questions en français, d'abord pour la recherche, puis pour la **Rédaction**. Il ne démontre aucune performance générale.
_Avoid_: Benchmark

**Question avec réponse**:
Une question du **Pilote** dont au moins un **Passage** attendu a été annoté avant toute recherche. Les autres sont des questions sans réponse.
_Avoid_: Question positive

**Passage attendu**:
Un **Passage** annoté à la main comme contenant la réponse à une question du **Pilote**.
_Avoid_: Preuve, bonne réponse

**Réponse utile**:
Une réponse du **Pilote** qui répond à la question, contient les éléments indispensables fixés avant l'essai, et dont chaque **Affirmation** affichée a un **Soutien** réel. Le jugement est oui ou non.
_Avoid_: Bonne réponse, réponse pertinente

**Trace technique**:
L'enregistrement du déroulement d'une rédaction, effacé avec la question ou l'**Article** concerné, et au plus tard après 30 jours.
_Avoid_: Historique

**Trace du pilote**:
L'enregistrement d'une question du **Pilote** et de ses résultats, conservé à part et sans donnée personnelle.
_Avoid_: Trace technique

**Article de mise au point**:
Un **Article** déjà utilisé pour construire ou corriger Aplomb, donc exclu du **Pilote**.
_Avoid_: Article de test
