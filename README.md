# Aplomb

Aplomb aide à lire un article arXiv en anglais et à vérifier ce qu'on en dit. Tout se passe sur ta machine : l'article, tes questions et leurs réponses n'en sortent pas.

- Colle un identifiant arXiv. Aplomb vérifie que le PDF reçu est bien le bon article, dans la bonne version.
- Pose une question en français. Aplomb montre les passages proches et les surligne dans le PDF.
- Copie un passage avec sa page et sa référence APA.
- Un doute sur une position, un tableau ou un chiffre est toujours écrit.

![Une question en français, ses passages proches, et l'un d'eux surligné dans le PDF](docs/captures/chercher.png)

*Les captures montrent « Quillon », un faux article écrit pour tester Aplomb. Ses chiffres sont inventés. La recherche et la réponse, elles, viennent des vrais modèles.*

## Ce qu'Aplomb fait, et ce qu'il ne fait pas

| Il fait | Il ne fait pas |
|---|---|
| Vérifie que le PDF reçu est le bon article, dans la bonne version | Chercher des articles à ta place |
| Cherche en français dans un article en anglais | Traduire l'article |
| Surligne les passages sur la vraie page | Garantir qu'un passage proche répond à ta question |
| Retrouve un chiffre rédigé dans la cellule ou la phrase citée | Dire si une phrase est vraie |
| Écrit quand il doute, et ne surligne alors rien | Donner un score de confiance |

## Installer et lancer

Il faut Linux, `git`, `make`, [uv](https://docs.astral.sh/uv/) et [Node.js](https://nodejs.org/) 22. Python 3.11 est installé par uv s'il manque.

```bash
git clone https://github.com/Aymenchaghoub/aplomb.git
cd aplomb
make setup
make run
```

Ouvre ensuite http://127.0.0.1:8400. Pour arrêter : `Ctrl+C` dans le terminal. La bibliothèque est dans `data/aplomb/` : tu la retrouves au prochain lancement.

Docker marche aussi, avec `make docker-up`. Les autres installations, les réglages et les sauvegardes sont dans le [guide de déploiement](docs/deploiement.md).

### Mettre à jour

Arrête Aplomb, puis, depuis son dossier :

```bash
git pull
make setup
make run
```

Tes articles, tes PDF, tes marque-pages et tes questions restent. Les réponses rédigées peuvent être effacées quand le contrôle des chiffres change : il suffit de reposer la question. Pour plus de sûreté, copie d'abord le dossier `data/aplomb/`.

## Utiliser

1. **Importe un article.** Colle un identifiant (`1706.03762`), un identifiant avec version (`1706.03762v7`) ou un lien arXiv. L'import prend en général moins d'une minute : arXiv demande d'attendre entre deux requêtes.
2. **Lis.** Le PDF s'ouvre à la page où tu l'as laissé. La fiche d'identité donne les auteurs, les versions et les éventuels retraits.
3. **Commence par une question de départ, ou pose la tienne en français.** La première fois, Aplomb propose de télécharger ses modèles de recherche : environ 623 Mo, une seule fois. Six questions de départ montrent les sections où lire, d'après les titres de l'article.

   ![Pour « Quelles limites les auteurs reconnaissent-ils ? », les deux sections où lire, et la première surlignée dans le PDF](docs/captures/commencer.png)

4. **Ouvre un passage.** Aplomb le relit dans la page avant de le surligner. S'il doute, il ouvre la page sans rien surligner.
5. **Copie avec la référence.** Le passage part avec sa page et sa référence APA.
6. **Ouvre une section.** « Plan de l'article » liste les titres reconnus dans le PDF, avec leur page. Il peut en manquer.
7. **Retrouve un chiffre.** « Où est ce chiffre ? » liste jusqu'à 60 endroits où Aplomb retrouve un nombre, dans le texte et les tableaux qu'il a pu lire. La bibliographie n'en fait pas partie. Aucun modèle n'est nécessaire.

Une fois l'article et les modèles sur ta machine, tout marche sans connexion.

### Rédiger une réponse (expérimental, facultatif)

Aplomb est complet sans cette partie. Avec [Ollama](https://ollama.com/), un petit modèle peut écrire une réponse à partir des passages proches :

```bash
ollama pull qwen3.5:4b
```

Recharge la page, puis ouvre « Rédaction expérimentale » sous la question et active-la. Elle est **désactivée au départ, parce que l'essai a échoué** : une seule réponse jugée utile et bien appuyée sur 12, pour un seuil fixé à 8. Le détail est dans les [résultats](docs/evaluation/resultats-redaction.md). Le contrôle a été corrigé depuis, et cette nouvelle version n'a pas encore été mesurée.

Sans carte graphique, une réponse prend environ 33 secondes (médiane de l'essai), et 62 au plus. Sur une machine déjà occupée, une réponse a pris 113 secondes. Aplomb arrête d'attendre un modèle qui n'envoie rien pendant 3 minutes. Les passages s'affichent sans attendre, et tu peux lire ou annuler pendant ce temps.

| Statut affiché | Ce qu'il veut dire |
|---|---|
| Chiffre retrouvé dans le tableau | Aplomb recopie la case, avec sa ligne et sa colonne. Les mots du modèle ne sont pas affichés |
| Chiffre retrouvé dans le passage | La valeur est dans la phrase citée. À qui elle se rapporte reste à vérifier |
| Deux valeurs dans l'article | Le texte et un tableau donnent deux valeurs. Aplomb montre les deux et ne choisit pas |
| À vérifier dans le passage | Aucun chiffre à contrôler : lis le passage |

Une affirmation qui échoue au contrôle est retirée. **Le sens d'une phrase n'est jamais contrôlé.**

Un exemple où le modèle a répondu juste, ce qui n'est pas le cas le plus courant :

![Une réponse rédigée, et le fil qui relie son chiffre à la cellule du tableau](docs/captures/reponse.png)

![« Déplier la preuve » : la phrase, le passage, puis la vraie page](docs/captures/preuve.png)

## Limites

Les chiffres viennent d'essais publiés, échecs compris. Le résumé est aussi dans les [notes de version](CHANGELOG.md).

- **Recherche, ce qu'une personne a jugé.** Sur 24 questions, un des cinq passages affichés répond vraiment dans **10** cas, et au moins en partie dans **17**. Pour les autres questions, aucun bon passage n'a été jugé : 7 en comptant « en partie », 14 sinon. Elles sont **non jugées**, ce qui n'est pas un échec. Il n'y a eu qu'un seul juge, l'auteur du projet, et aucun étudiant n'a été observé.
- **Recherche, chiffres provisoires.** Sur 41 autres questions, un bon passage était parmi les cinq premiers 35 fois, d'après des annotations écrites par des agents d'IA que personne n'a relues. Le résultat change beaucoup d'un article à l'autre. La recherche n'est plus réglée sur aucune de ces 65 questions. Le détail est dans les [résultats](docs/evaluation/resultats-recherche.md).
- **Passages hors sujet.** Une question trop générale peut ramener des passages hors sujet, sans avertissement : nomme un modèle, une mesure ou un tableau. Dans une revue qui imprime ses références sans titre, elles peuvent prendre la place de bons passages.
- **Six questions de départ.** Aplomb choisit les sections d'après leurs titres, sans lire leur contenu. Sur 39 essais où l'article répondait, le bon endroit était proposé 32 fois : 29 par les titres, 3 par le retour à la recherche. Ces annotations sont provisoires. Une section peut être longue, et certains articles ont des titres qu'Aplomb ne reconnaît pas : il revient alors à la recherche.
- **Tableaux.** Un tableau sans filets, ou à la structure ambiguë, n'est pas interprété. Aplomb le dit et ouvre la page.
- **Formules et figures.** Elles se lisent dans le PDF, mais la recherche les ignore.
- **PDF scannés.** Refusés : sans texte imprimé, il n'y a rien à vérifier.
- **Taille.** Un PDF de plus de 80 Mo ou de plus de 400 pages est refusé.
- **Machine.** Essayé sous Linux, avec 32 Go de mémoire et sans carte graphique. La recherche en utilise environ 1,4 Go. macOS et Windows n'ont pas été essayés.
- **PDF piégés.** Le moteur qui lit les PDF, MuPDF 1.28.7, contient la correction des failles publiées qui touchent Aplomb. Il est aussi enfermé : sous Linux, le processus de lecture n'a accès ni au réseau ni à tes autres fichiers. Une faille encore inconnue reste possible. Le détail est dans le [guide de déploiement](docs/deploiement.md#le-moteur-qui-lit-les-pdf).
- **PDF sans bibliothèque.** Si la base est perdue, Aplomb met les PDF de côté au lieu de les effacer, et propose de les restaurer. Les marque-pages et les questions, eux, ne reviennent qu'avec une [sauvegarde](docs/deploiement.md#si-la-base-est-perdue-ou-remplacée).
- **Une personne, une machine.** Pas de compte ni de mot de passe : Aplomb n'écoute que sur `127.0.0.1`.

## Suite prévue

La version candidate 1.0.0-rc.1 est à l'essai. La version 1.0 n'est pas encore publiée. Ensuite :

- **La rédaction d'une réponse.** Elle reste désactivée et expérimentale. Elle ne sera proposée par défaut qu'après une nouvelle mesure réussie, sur de nouvelles questions.
- La validation des autres annotations, si possible par une seconde personne, puis un essai avec un étudiant.
- Relire un article déjà importé sans perdre ses questions ni sa dernière page lue ([#80](https://github.com/Aymenchaghoub/aplomb/issues/80)).
- Les bibliographies sans titre et les titres de section des revues.

## Comment ça marche

```mermaid
flowchart LR
  A[arXiv] -->|notice, versions, PDF| B[Import]
  B -->|processus séparé| C[Passages, tableaux, positions]
  C --> D[(SQLite et PDF)]
  Q[Question en français] --> E[Encodeur, puis relecture des 20 premiers]
  D --> E --> F[Cinq passages proches]
  F -.->|facultatif| G[Ollama]
  G -.-> H[Contrôle des chiffres par le code]
  F --> I[Page du PDF]
  H -.-> I
```

- Un seul serveur Python (FastAPI) sert l'API et l'interface (React, PDF.js). Chaque PDF est lu dans un processus à part.
- Les modèles de recherche tournent sur le processeur avec onnxruntime.
- Avant de surligner un passage, le navigateur relit la zone et compare les mots.
- Un texte que personne ne peut voir dans le PDF n'est jamais lu.

Les choix et leurs raisons sont dans [`docs/adr/`](docs/adr/).

> [!NOTE]
> Ce dépôt s'appelait `arxiv-rag-research-assistant`. Il contenait un assistant RAG et un benchmark synthétique. Ils sont retirés : leurs scores ne mesuraient rien. Ils sont [archivés](archive/README.md) avec un avertissement.

## Développer

```bash
make test
make lint
```

Les tests n'appellent jamais arXiv : un faux serveur le remplace.

| Dossier | Contenu |
|---|---|
| `aplomb/` | Application Python : import, lecture du PDF, recherche, API |
| `web/` | Interface React |
| `tests/`, `web/tests/` | Tests Python et tests dans un navigateur |
| `docs/` | Décisions, design, évaluation, licences, audit de l'ancien projet |

Le vocabulaire du projet est dans [`GLOSSARY.md`](GLOSSARY.md).

## Licence

[AGPL 3.0](LICENSE). Les composants tiers gardent la leur : voir l'[inventaire](docs/licences/README.md). Aucune image Docker n'est distribuée. Les articles gardent la licence choisie par leurs auteurs.
