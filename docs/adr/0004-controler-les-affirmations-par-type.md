# Contrôler chaque affirmation selon son type

Statut : accepté, 24 décembre 2026. Corrigé le 25 décembre 2026 : l'incertitude du surlignage est séparée de celle de la structure du tableau. Complété le même jour : un chiffre dont la lecture est douteuse n'est pas affiché. Précisé ensuite : ce qui rend une lecture douteuse, et le message pour un chiffre situé dans une phrase. Complété à l'étape 6, après les premiers essais avec de vrais modèles : ligne ou colonne oubliée, ligne voisine, deux valeurs dans l'article. Modifié après la mesure du pilote et une cinquième relecture : la ligne affichée pour un tableau est écrite par le code. Resserré après une relecture de plus : rang, unité de la légende et condition des deux valeurs.

Vérifier qu'un chiffre figure dans le passage cité ne suffit pas : le 23,75 de ByteNet, attribué au Transformer pendant l'audit, était bien dans le passage. Le contrôle dépend donc du type d'affirmation, et son échec retire l'affirmation au lieu de la présenter comme une absence dans l'article.

## Contrôles et statuts affichés

| Affirmation | Contrôle automatique | Statut si le contrôle réussit |
|---|---|---|
| Chiffre issu d'un tableau | La rédaction fournit ligne, colonne, groupe d'en-têtes s'il y en a un, valeur et unité dans un format structuré. Le code compare avec la cellule extraite. Tout écart de ligne, de colonne, de groupe ou de valeur entraîne le retrait. L'unité suit le tableau des unités, plus bas. | « Chiffre retrouvé dans le tableau », avec ligne, colonne et groupe |
| Chiffre issu du texte | Le chiffre et son unité figurent dans le passage cité. | « Chiffre retrouvé dans le passage » |
| Sans nombre reconnu | Le passage cité existe. | « À vérifier dans le passage » |

Si le contrôle échoue, l'affirmation est retirée.

### Ce que les petits modèles oublient ou confondent

Observé sur de vraies sorties, avec *Attention Is All You Need* :

- **Ligne ou colonne oubliée.** Le code la retrouve seulement si une seule possibilité existe. Pour la ligne : une seule ligne contient la valeur, et la phrase la nomme mieux que toutes les autres. Pour la colonne : la ligne ne contient la valeur qu'une fois. Sinon, l'affirmation est retirée. Rien n'est deviné.
- **Ligne voisine.** « L'ensemble GNMT obtient 39,92 » cite la valeur du modèle seul. L'affirmation est retirée si la phrase nomme une autre ligne ou une autre colonne que celle de la valeur.
- **Copie en anglais, remarque sur la question, phrase vide.** Ce ne sont pas des explications en français : elles sont retirées ou ignorées.
- **Même fait répété.** Une seule des phrases presque identiques est affichée.

### La ligne d'un tableau est écrite par le code

Une cinquième relecture a trouvé des phrases fausses sous « Chiffre retrouvé dans le tableau ». « Alder obtient 8 avec dropout » était accepté pour la ligne « Alder without dropout ». « 65 paramètres » l'était pour une colonne « Params (M) ». Interdire un mot de plus à chaque relecture ne suffit pas.

**La phrase du modèle n'est donc plus affichée pour un chiffre de tableau.** Aplomb recopie la case : « Tableau 2, ligne « Transformer (big) », colonne « EN-DE » : 28.4 ». Les intitulés et la valeur gardent l'écriture de l'article. Cette ligne est juste si le tableau a été bien lu. Elle peut encore être hors sujet.

Les règles ci-dessous continuent de retirer une affirmation dont la phrase contredit la case : elles repèrent un modèle qui a mal compris. Elles retirent aussi des affirmations justes. Les alléger est possible, mais seulement avec une nouvelle mesure.

### Ce que la phrase dit de la cellule

La bonne cellule ne suffit pas : la phrase peut parler d'autre chose. Une cellule donne une valeur, rien de plus. Une affirmation est donc retirée si la phrase :

- emploie un mot propre à une autre ligne, par exemple « grand » ou « ensemble » ;
- nomme une autre paire de langues que la colonne, ou la même dans l'autre sens ;
- nomme la mesure d'une autre colonne, par exemple « le coût » pour un score ;
- donne une autre unité que l'article ;
- est négative, compare ou parle d'une différence : « n'atteint pas 41,8 », « dépasse 41,8 », « gagne 41,8 points » ;
- contient un signe qui peut changer la valeur, comme « > », « ± » ou un tiret isolé devant le nombre ;
- donne un second nombre qui n'est ni dans la ligne, ni dans la colonne, ni dans la légende avec le même mot. Pour une légende « with beam size 4 », « un faisceau de 4 » est accepté, « un score de 4 » est refusé ;
- compte autre chose que la colonne : « 12 têtes » pour une colonne de couches ;
- appelle « score », « points » ou « taux » une valeur que le tableau ne présente pas comme une note ;
- emploie un mot qui n'est ni un mot usuel pour donner une valeur, ni un mot du tableau, par exemple « échoue », « perd » ou « avant ».

Une case qui contient plus qu'une valeur, comme « 8 / 10 » ou « 8:20 », n'est pas contrôlée. Une unité écrite dans la légende à côté d'une mesure ne vaut que pour cette mesure, avec ou sans parenthèses : « Accuracy in percent, and the number of parameters » ne donne pas d'unité à la colonne des paramètres.

La dernière règle est une liste de mots permis, pas de mots interdits. Elle retire aussi des phrases justes : c'est le prix choisi.

### Ce que la phrase dit d'un chiffre du texte

Une phrase sur un passage de texte ne peut pas suivre la même règle, car son vocabulaire est ouvert. Elle est retirée si :

- elle nomme un modèle ou un jeu de données absent du passage et de la question. Le nom que les auteurs donnent à leur travail en première page est accepté quand le passage dit « our » ou « we » ;
- la phrase anglaise qui contient le chiffre parle d'une autre taille de modèle ou d'une autre paire de langues ;
- elle nie ce que le passage affirme, ou l'inverse ;
- elle présente comme une différence un chiffre qui n'en est pas une ;
- elle contient une quantité que le passage n'a pas, même sans chiffre : « la moitié », « une douzaine », « la 2e couche », « ½ », « 4h30 », « et demie » ;
- elle relie deux nombres, ou un nombre et une durée, d'une façon que le passage n'écrit pas : « 2 sur 8 », « de 2 à 8 », « 8 par jour » ;
- elle écrit un nombre qui se lit de deux façons : « 4,000 » vaut 4 en français et 4000 dans l'article.

Un nom est comparé en entier : « ResNet-10 » n'est pas dans « ResNet-101 ». Un rang va avec son nom : « la 2e couche » n'est pas soutenue par « a second model », ni « la première couche » par « one model ». Un billion français vaut mille « billions » anglais : « 175 billions » n'est pas « 175 billion ».

Sept relectures ont cherché des phrases fausses acceptées. Chacune en a trouvé de nouvelles : la liste n'est donc pas complète. Une phrase fausse écrite autrement peut encore passer. Le statut « Chiffre retrouvé dans le passage » dit donc seulement que la valeur est dans le passage : à qui elle se rapporte reste à vérifier.

### Deux valeurs dans l'article

Quand le texte donne, pour la même ligne et la même condition, une valeur différente de celle du tableau, le statut devient « Deux valeurs dans l'article ». Les deux endroits sont montrés et Aplomb ne choisit pas. C'est le cas des scores 41,8 (tableau 2) et 41,0 (section 6.1) d'*Attention Is All You Need*.

La comparaison marche dans les deux sens : la phrase peut reprendre la valeur du tableau ou celle du texte. « Our big model » désigne la ligne « Transformer (big) », mais « our big LSTM » désigne un autre modèle. Entre le nom du modèle et la valeur, et juste après la valeur, seuls des mots usuels ou des mots du tableau sont acceptés : « 41.0 with beam size 8 » n'est pas comparé à un tableau fait avec un faisceau de 4, ni « 41.0, improving to 41.8 with averaged checkpoints ».

Le texte doit aussi dire la condition que la légende annonce : un jeu de test (« newstest2013 »), un nombre (« beam size 4 ») ou un réglage (« ensemble », « development set »). S'il ne la dit pas, rien ne prouve que les deux valeurs parlent de la même chose, et Aplomb ne les rapproche pas.

La recherche est volontairement étroite : elle peut manquer un second endroit. L'interface ne dit donc jamais qu'il n'existe qu'une valeur.

## Surlignage, structure ou lecture incertains

Ce sont trois incertitudes différentes, définies dans l'[ADR 0001](0001-separer-position-et-soutien.md). Le contrôle de valeur dépend de la structure du tableau et de la lecture du chiffre, pas du surlignage.

Une valeur absente du passage cité est retirée dans tous les cas. Sinon :

| Situation à l'endroit cité | Contrôle | Affichage |
|---|---|---|
| Structure reconnue, surlignage fiable | Normal | Selon le résultat du contrôle |
| Structure reconnue, surlignage incertain, par exemple une cellule qui touche un filet | Normal | S'il réussit, « Chiffre retrouvé dans le tableau », avec ligne, colonne et groupe. La page s'ouvre avec l'avertissement, sans surlignage |
| Structure non reconnue ou ambiguë : ligne, colonne ou groupe incertain, valeur sous plusieurs colonnes | Impossible | Le chiffre n'est pas affiché. Le message de contrôle impossible le remplace. Un bouton ouvre la page |
| Lecture du chiffre douteuse, par exemple un appel de note collé au nombre ou au titre de sa colonne, même si la structure est reconnue | Impossible | Le même : chiffre non affiché, message de contrôle impossible, même bouton |

Le message dépend de l'endroit cité :

| Endroit cité | Message de contrôle impossible |
|---|---|
| Tableau | « Un chiffre n'a pas pu être contrôlé : lis-le directement dans le tableau. » |
| Phrase | « Un chiffre n'a pas pu être contrôlé : lis-le directement dans le passage. » |

### Quand une lecture est-elle douteuse ?

Seulement si un **signe relevé dans le PDF** laisse un doute sur les caractères qui forment le nombre, par exemple un appel de note collé au chiffre. Le nombre de décimales n'est pas un signe de doute.

Deux exemples, dans un tableau de structure reconnue :

| Dans le PDF | Texte extrait | Lecture | Contrôle |
|---|---|---|---|
| 28.4 suivi d'un 1 collé, plus petit ou surélevé | « 28.41 » | Douteuse : le 1 est peut-être un appel de note | Impossible : 28,4 et 28,41 sont tous deux non contrôlés |
| 23.75, tous les chiffres de même taille et sur la même ligne | « 23.75 » | Claire | Normal : 23,75 est retrouvé si la ligne, la colonne et le groupe correspondent, sinon l'affirmation est retirée |

Quand la lecture est douteuse, une valeur n'est absente que si elle ne correspond à **aucune lecture possible**. Dans le premier cas, une rédaction qui annonce 30,2 est donc retirée.

Les deux derniers cas donnent un **chiffre non contrôlé**. Ce n'est ni une affirmation retirée, ni une preuve non trouvée, et il est compté à part. Il ne devient pas non plus « À vérifier dans le passage » : ce statut afficherait un chiffre peut-être mal attribué ou mal lu, ce que la V1 s'interdit.

« À vérifier dans le passage » reste réservé aux affirmations sans nombre reconnu et aux cas de nombres en lettres décrits plus bas.

## Type d'affirmation et unités

Le type est déterminé par le code, pas par la rédaction. Un chiffre situé dans un tableau passe toujours le contrôle de tableau, même si la rédaction l'annonce comme du texte.

**Limite.** Retrouver un chiffre dans une phrase ne prouve pas qu'il est attribué au bon modèle ou à la bonne condition. L'interface le rappelle. Le mot « étayée » est réservé au jugement humain du pilote et n'est jamais affiché.

L'unité d'un chiffre de tableau est cherchée dans la cellule, puis l'en-tête, puis la légende.

| Unité dans le tableau | Unité annoncée par la rédaction | Résultat |
|---|---|---|
| Trouvée | Identique | Contrôle réussi |
| Trouvée | Différente | Affirmation retirée |
| Trouvée | Aucune | Valeur gardée. L'unité du tableau est affichée et identifiée comme telle. L'oubli est compté dans les traces |
| Introuvable | Une unité est annoncée | Affirmation retirée |
| Introuvable | Aucune | Valeur gardée avec sa ligne, sa colonne et la mention « unité non précisée » |

Les nombres sont lus selon la langue de chaque côté : « 28,4 » et « 4 000 » en français, « 28.4 » et « 4,000 » en anglais. Aucun arrondi.

## Nombres écrits en lettres

Un nombre écrit en lettres est contrôlé comme un chiffre quand il est reconnu. La comparaison porte sur la valeur : « huit », « eight » et « 8 » sont équivalents. S'il n'est pas reconnu, l'affirmation reste « À vérifier dans le passage ».

**Exception.** « un », « une », « a », « an » et « one » ne sont pas contrôlés comme des chiffres, sauf s'ils sont suivis d'une unité de mesure reconnue. En cas de doute, l'affirmation reste « À vérifier dans le passage ». C'est le cas de « 1 couche » dans la réponse face à « one layer » dans le passage.

## Abstention et pannes

La sortie structurée contient des affirmations, des abstentions, ou les deux. Une abstention déclare qu'aucun passage fourni ne répond, à toute la question ou à une partie nommée.

| Sortie de la rédaction | Affichage |
|---|---|
| Affirmations dont le contrôle réussit | Chacune avec son statut |
| Chiffre non contrôlé | Le message de contrôle impossible et un bouton qui ouvre la page, jamais le chiffre |
| Abstention sur toute la question | « Preuve non trouvée » et passages proches |
| Abstention sur une partie | « Preuve non trouvée » pour cette partie, le reste suit ses propres contrôles. La partie n'est affichée que si elle recopie des mots de la question, dans le même ordre : les petits modèles y écrivent souvent un commentaire |
| Toutes les affirmations retirées | Message de retrait et passages proches, jamais « Preuve non trouvée » |
| Sortie invalide | Panne de rédaction et passages proches |

Seule une abstention déclarée produit « Preuve non trouvée ». Une sortie est invalide si elle ne respecte pas le format, si elle est vide, ou si elle contient à la fois une abstention totale et des affirmations.

La valeur fausse d'une affirmation retirée n'est jamais montrée, seulement gardée dans les traces. Le nombre d'affirmations retirées est mesuré et publié avec les résultats du pilote. Les chiffres non contrôlés sont comptés à part.

## Considered Options

- **Afficher la phrase du modèle pour un chiffre de tableau, avec une liste de mots permis** : retenu à l'étape 6, puis rejeté. Chaque relecture trouvait une nouvelle phrase fausse faite de mots permis.
- **Vérifier seulement la présence du chiffre** : rejeté, l'erreur ByteNet passerait.
- **Afficher « À vérifier dans le passage » pour un chiffre dont la structure est ambiguë** : retenu le 24 décembre, puis rejeté le 25. Un chiffre attribué à la mauvaise ligne aurait été affiché.
- **Afficher avec un avertissement un chiffre dont la lecture est douteuse** : rejeté. « 28,4 » suivi de l'appel de note 1 se lit « 28,41 » : le contrôle confirmerait une valeur fausse.
- **Faire juger le soutien par un second LLM** : rejeté pour la V1. Il ajoute un juge non étalonné et du temps de calcul.

## Consequences

- « Transformer (big), EN-DE, 23.75 » doit échouer. La CI le teste avec une sortie de rédaction enregistrée, comme l'abstention, la sortie invalide et le retrait total. Ces tests portent sur les contrôles, pas sur le modèle.
- « Transformer (big), EN-DE, 23.75 » dans un tableau de structure ambiguë, où 23.75 figure bien : la valeur ne s'affiche pas, le message de contrôle impossible la remplace et le cas est compté comme non contrôlé, pas comme retiré. La CI le teste aussi avec une sortie de rédaction enregistrée.
- Un score suivi d'un appel de note collé, dans un tableau de structure reconnue : même résultat et même test. Un score à deux décimales lu clairement, comme 23.75, est aussi testé : il reste contrôlé normalement.
- Un chiffre de lecture douteuse situé dans une phrase : la valeur ne s'affiche pas et le message renvoie au passage, pas au tableau. La CI le teste aussi.
- Une valeur calculée par le modèle, comme un écart entre deux scores, est retirée : elle ne figure pas dans le passage.
- Un tableau mal reconstruit sans que le doute soit détecté fait retirer des affirmations exactes. Le taux de retrait mesure aussi l'extraction.
- Un chiffre exact n'est pas affiché si la structure du tableau est ambiguë ou si sa lecture est douteuse. C'est le prix pour ne jamais afficher un chiffre mal attribué ou mal lu.
- Aucun contrôle automatique n'établit le soutien d'une affirmation. Il se juge à la main.
