# 04 · Audit scientifique du RAG

> **Note du 24 décembre 2026.** Ce document reste le constat ou la proposition d'origine. Le protocole de la section 6 est remplacé par le [protocole du pilote](../evaluation/protocole-pilote.md). La reformulation anglaise est écartée pour la V1, et le pilote est jugé à la main. Voir l'[ADR 0002](../adr/0002-recherche-francaise-par-encodeur-multilingue-local.md) (recherche en français) et l'[ADR 0004](../adr/0004-controler-les-affirmations-par-type.md) (affirmations).

**Conclusion.** Il existe une recherche documentaire réelle. Le projet n’a démontré ni la fidélité des réponses générées, ni la supériorité d’une configuration. Trois défauts indépendants suffisent à invalider la lecture du tableau de résultats actuel. L’article sélectionné peut être faux, les sources ne sont pas reliées aux affirmations et les scores exportés sont calculés sans interroger le corpus.

## 1. Quel texte a réellement été indexé ?

Le chargeur envoie une recherche textuelle triée par date de soumission et retient le premier résultat. Le [manuel arXiv](https://info.arxiv.org/help/api/user-manual.html) distingue ce mode de la résolution par `id_list`. Dans le cas testé, la recherche de `1706.03762` ramène un article qui cite cette référence. Le même défaut figure dans la sortie historique du notebook 01 et dans sa réexécution.

| Mesure obtenue avec PDFParser | Article récupéré par défaut | Contrôle par identifiant exact |
|---|---:|---:|
| Identifiant retourné | [2511.05535v1](https://arxiv.org/abs/2511.05535v1) | [1706.03762v7](https://arxiv.org/abs/1706.03762v7) |
| Pages | 20 | 15 |
| Caractères du texte concaténé | 50 947 | 39 606 |
| Tokens cl100k_base | 11 984 | 10 218 |
| Passages par tokens, taille 512 et chevauchement 50 | 26 | 23 |
| Sections reconnues | Abstract seul | Abstract, Introduction, Results, Conclusion |

La première extraction classe 50 578 caractères sous « Abstract ». Sur le Transformer, « Introduction » en absorbe 19 756 et « Conclusion » 10 684. Les expressions régulières de `app/ingestion/pdf_parser.py:84-119` ne prennent qu’une occurrence de quelques titres anglais et écartent le préambule avant le premier titre détecté. La méthode et la bibliographie ne sont pas isolées. Il est donc imprudent d’attribuer à la conclusion tous les passages qui en héritent.

Le texte PyMuPDF conserve des éléments utiles mais perd des relations visuelles. En [page 8](https://arxiv.org/pdf/1706.03762v7#page=8), intitulés, noms de modèles et chiffres du tableau 2 se succèdent sur des lignes séparées. La formule du taux d’apprentissage en [page 7](https://arxiv.org/pdf/1706.03762v7#page=7) perd une partie des positions d’indices et d’exposants. La comparaison avec le PDF et l’extraction en mode mise en page montre la nécessité de préserver les coordonnées. Aucun résultat sur PDF scannés ou OCR.

**Désaccord interne à la source.** Le résumé et le tableau 2 donnent 41,8 BLEU en anglais-français. Le paragraphe de la section 6.1 donne 41,0. Les deux valeurs sont présentes dans le [PDF v7](https://arxiv.org/pdf/1706.03762v7#page=8). Le futur jeu d’annotations doit indiquer quelle zone est visée ou accepter une réponse qui expose les deux valeurs. Décider arbitrairement que l’une est vraie fausserait l’évaluation.

## 2. Essai réel de découpage et de recherche

### Méthode et limites

Essai indépendant du runner du dépôt. Le script privé `$A/probe.py` décrit dans [02](02-tests-locaux.md) utilise les classes du commit audité sur le PDF exact. MiniLM `sentence-transformers/all-MiniLM-L6-v2`, révision `1110a243fdf4706b3f48f1d95db1a4f5529b4d41`, donne 384 dimensions. Limite observée de 256 unités du tokenizer, conforme à la [fiche du modèle](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2). Le comptage inclut les tokens spéciaux avant troncature. Le tokenizer du découpage est différent de celui de l’encodeur.

Pour chaque stratégie, les mêmes passages ont alimenté une collection Chroma 0.5.23 neuve et un fichier BM25 séparé, puis la fusion du dépôt. Cette préparation est volontairement explicite car la route d’import ne construit pas BM25. Les trois premiers résultats ont été comparés au texte et à l’ID des passages d’origine. Ce contrôle confirme leur provenance dans ce banc isolé. Il ne valide pas leur pertinence.

| Découpage sur 1706.03762v7 | Passages | Tokens cl100k min / médiane / max | Au-delà de la fenêtre MiniLM | Page renseignée |
|---|---:|---:|---:|---:|
| Récursif, 512 caractères, chevauchement 50 | 92 | 25 / 103,5 / 294 | 0 | 0 |
| Tokens, taille 512, chevauchement 50 | 23 | 54 / 512 / 513 | 22 | 0 |
| Cinq phrases NLTK | 72 | 37 / 135,5 / 506 | 4 | 0 |
| Page | 15 | 245 / 760 / 1 000 | 12 | 15 |
| Section, seuil 1 000 tokens puis 512 caractères | 86 | 25 / 105,5 / 476 | 1 | 0 |
| Sémantique MiniLM, seuil percentile | 20 | 13 / 127 / 5 546 | 6 | 0 |

Le réglage « fixed_size » de l’interface devient `token` dans `frontend/streamlit_app.py:148-150`. Pour **22 passages sur 23**, la représentation dense est calculée sur une entrée tronquée. Le texte complet est stocké et peut réapparaître dans le contexte. Un chiffre visible après récupération peut donc ne jamais avoir été encodé. Le maximum de 513 correspond au recomptage des portions décodées puis nettoyées (`chunkers.py:248-262`). L’approche par page conserve la localisation mais ne résout pas la troncature.

### Questions et règle de comptage

| N° | Question réellement utilisée | Marqueur recherché | Page de contrôle |
|---|---|---|---|
| 1 | What BLEU score did the Transformer achieve on WMT 2014 English-to-German? | 28.4 | 1, 8 |
| 2 | What BLEU score did the Transformer achieve on WMT 2014 English-to-French? | 41.8, résumé et tableau seulement | 1, 8 |
| 3 | How many warmup steps were used in the learning rate schedule? | 4000 | 7 |
| 4 | Which GPU model was used for training? | P100 | 2, 7, 8 |
| 5 | How many steps were the base models trained for? | 100,000 | 7 |
| 6 | How many parallel attention heads are used? | h = 8, espaces facultatifs | 5 |
| 7 | Quel modèle de GPU a servi à l’entraînement ? | P100 | 2, 7, 8 |
| 8 | What was the measured water consumption of the training cluster in litres? | Aucun élément de réponse repéré | Cas négatif |

Pour Q1 à Q6, compter une réussite si le marqueur apparaît dans le premier passage ou dans l’un des trois premiers. Les cellules indiquent **nombre au rang 1 / nombre dans les trois premiers**, chacun sur six questions. Six stratégies × trois moteurs × huit questions donnent 144 recherches de haut niveau, avec des sous-requêtes supplémentaires pour la fusion. Q7 et Q8 restent séparées.

| Stratégie | Dense | BM25 | Fusion RRF |
|---|---:|---:|---:|
| Récursif | 4 / 5 | 2 / 4 | 2 / 5 |
| Tokens | 3 / 5 | 3 / 6 | 3 / 6 |
| Phrases | 4 / 6 | 4 / 4 | 5 / 6 |
| Page | 4 / 4 | 5 / 6 | 4 / 6 |
| Section | 5 / 5 | 2 / 4 | 3 / 5 |
| Sémantique | 0 / 2 | 5 / 6 | 0 / 5 |

**Interprétation stricte.** Ce sont des décomptes de présence textuelle. Un nombre peut concerner un autre modèle, une réponse correcte peut s’écrire différemment, et Q2 exclut délibérément l’autre formulation. Des passages plus longs ont davantage de chances de contenir le marqueur. Le même k ne fixe pas le budget en tokens. Les six questions ont été construites après lecture du PDF. Un seul article, chiffres faciles à repérer, questions corrélées et absence de corpus distracteur interdisent de sélectionner un gagnant.

Pour Q7, sur le découpage récursif, le marqueur P100 est au rang 2 pour chacun des trois moteurs. Cette traduction d’une question déjà testée ne valide pas la recherche en français. Pour Q8, les 18 combinaisons renvoient chacune trois passages. Retrouver des voisins ne suffit pas pour décider de répondre.

**Autres modèles.** GTE-large a fait l’objet d’un essai limité, classé **non concluant** sous saturation. BGE-M3 est référencé et ses poids ont été téléchargés, benchmark **non exécuté**. Aucune comparaison de vitesse, de qualité multilingue ou de supériorité entre modèles n’en est tirée.

## 3. Ce que fait réellement l’application

- **Stockage.** `dense_retriever.py:59-68,139-158` convertit les listes en chaînes et omet les valeurs nulles. Comme les découpeurs ne fournissent pas d’ID stable, le second import du même lot porte le compteur de 23 à 46. Les cinq premiers indices observés deviennent 11, 11, 12, 12, 10. Les doublons consomment des places dans le contexte.
- **Dense.** Le code interroge Chroma avec les vecteurs calculés et conserve les distances. Il ne fixe pas explicitement la distance de collection, la révision du modèle ou un critère d’insuffisance. La métadonnée de page n’est disponible que pour la stratégie page.
- **Sparse.** `sparse_retriever.py:52-75,106-108` applique minuscules et découpage aux espaces. Ponctuation, formules, termes anglais et questions françaises peuvent diverger. Aucun rejet des scores nuls. Le fichier global manque après l’import normal et n’est pas filtré par collection lorsqu’il existe.
- **Hybride.** `hybrid_retriever.py:25-67` additionne les contributions `1 / (60 + rang)` avec rang initial 0. Chaque moteur ne fournit que k candidats. La clé de repli article et indice ignore la variante de découpage. Le code retient d’abord le texte sparse malgré le commentaire inverse. Sans BM25, les indices 13, 10 et 11 du résultat dense se retrouvent à l’identique en hybride. Avec l’index contrôlé, l’hybride mélange deux articles.
- **Contexte.** La recherche est répétée dans `query.py:77-90`. Le premier résultat sert aux sources, le second au LLM. Les journaux confirment les deux requêtes. Aucune divergence de sélection n’est affirmée pour un même appel mesuré. `rag_chain.py:17-18` concatène du texte sans ID, sans position, sans budget total et sans dédoublonnage. La consigne de citer et de s’abstenir n’est assortie d’aucune vérification.

## 4. Génération et fidélité

**Parcours livré.** L’appel Hugging Face échoue avant obtention d’une génération. Le serveur répète la question puis copie au maximum 500 caractères du premier passage. Sur le bon article en mode tokens, le chiffre 28,4 se trouve au-delà de cette limite. Sur la question de consommation d’eau, l’API présente également un extrait. Aucune mesure des hallucinations de Mistral n’est possible ici.

**Contrôle distinct.** Les trois passages denses récursifs sélectionnés par les modules du projet et son invite exacte ont été transmis à Ollama local, Gemma 3 4B, identifiant local `68ceab7e468a`, température 0, graine 10, contexte 4 096 et sortie limitée à 150 tokens. Le code de l’application n’intègre pas cette variante. Lecture manuelle des quatre réponses et confrontation au PDF.

| Cas | Indices envoyés | Observation et contrôle |
|---|---|---|
| Q1, score anglais-allemand | 50, 54, 3 | **Erreur d’attribution.** Le modèle donne 23,75 avec la référence [18]. La ligne correspond à ByteNet. La ligne Transformer (big), 28,4, manque dans ces passages. La bonne conduite était de s’abstenir. |
| Q3, échauffement | 49, 48, 47 | 4 000 étapes, exact en page 7. Le renvoi [1] n’est associé à aucun passage numéroté dans l’invite. |
| Q4, matériel | 47, 56, 53 | NVIDIA P100, exact en page 7. Le renvoi à la section 5.2 est vérifiable manuellement. |
| Q8, eau | 53, 50, 47 | Abstention appropriée. Les mentions de tableaux 2 et 3 ne démontrent pas à elles seules l’absence d’information dans tout l’article. |

L’erreur Q1 combine une sélection incomplète, un tableau aplati et une affirmation injustifiée. Le mot et le nombre existent dans le contexte. Un contrôle lexical les accepterait. Aucun taux d’hallucination généralisable à partir de ces quatre cas.

## 5. Validité de l’évaluation

**Le CSV ne mesure pas un système RAG.** `data/eval/test_questions.json` contient une liste vide. Le runner choisit deux questions génériques et deux références vagues. Pour chaque métrique il hache son nom, la question, la stratégie, le modèle et k. Il ramène le résultat entre 0,5 et 0,9. Aucune réponse, référence, source ni exécution n’entre dans cette opération. Deux questions × quatre stratégies × trois modèles × trois k donnent les 72 lignes. Le CSV a été reproduit à l’octet près. Modifier la référence seule laisse les lignes identiques. Le 0,8396 annoncé pour phrases, BGE-M3 et k=3 est le maximum d’une ligne synthétique. Le notebook 03 affiche des moyennes mais choisit le maximum individuel. Il ne justifie aucune recommandation.

**L’évaluateur Python suit un autre chemin.** Il appelle le chat dense à k=5, récupère ses sources, transforme une erreur en réponse vide, puis essaie RAGAS avec quatre métriques. Sans clé OpenAI du juge par défaut, il remplace la mesure par des intersections de mots uniques ASCII. Contrairement à la [fidélité définie par RAGAS 0.2.15](https://docs.ragas.io/en/v0.2.15/concepts/metrics/available_metrics/faithfulness/), aucune affirmation n’est contrôlée. Inverser les sujets de « Model A outperforms model B » donne un recouvrement de 1. Les accents et l’ordre des mots sont perdus ou déformés.

| Diagnostic lexical réellement produit | Recouvrement réponse / contexte | Question / réponse | Contexte / référence | Référence / contexte | Moyenne du code |
|---|---:|---:|---:|---:|---:|
| Q3 | 0,6316 | 1 | 0,0062 | 1 | 0,6595 |
| Q8 | 0,7808 | 1 | 0,0060 | 0,5 | 0,5717 |

Ces chiffres décrivent uniquement le mécanisme de secours. La répétition de la question suffit à saturer le deuxième score. La référence anglaise « Not reported. » de Q8 illustre le mauvais usage d’un recouvrement lexical pour une absence. **Juge RAGAS local non concluant.** Une tentative de fidélité sur Q1 hors application a dépassé 240 s. Une relance terminée avant l’arrêt a donné une valeur brute de 0,3333 avec Gemma juge de sa propre réponse. Une question, un juge non calibré et une machine saturée ne permettent aucune interprétation scientifique. Aucun autre essai engagé.

## 6. Protocole proposé pour le pilote étudiant

**3 articles anglais, 15 questions françaises, conclusions exploratoires.** Choisir trois sous-domaines de ML différents, avec un cas de tableau, un passage méthodologique et une limite explicite. Figer les versions et empreintes. Cinq questions par article, dont au moins une sans réponse, une sur les conditions d’un résultat et une demande d’explication. Les étudiants formulent les questions hors de leur spécialité avant lecture des réponses de référence. Un second lecteur contrôle les preuves, y compris les contradictions et les négatifs.

1. **Annoter** question française, intention, réponse admissible en français, extrait anglais exact, page et coordonnées, éléments indispensables, absence ou ambiguïté, aide pédagogique autorisée séparément. Documenter les désaccords. Définir les preuves sur le PDF indépendamment des chunks.
2. **Comparer** sur un article à la fois, mêmes passages, budget en tokens fixé, moteur dense, BM25 et fusion. Comparer français direct et reformulation anglaise enregistrée sans augmenter artificiellement le nombre de questions. Modifier un seul facteur à la fois.
3. **Mesurer la recherche** avec le nombre de questions répondables ayant une preuve suffisante dans les k premiers passages, son premier rang et la couverture des preuves multiples. Présenter les numérateurs et dénominateurs. Examiner à part les réponses impossibles.
4. **Mesurer la lecture** par exactitude des faits, couverture et justesse des citations, ouverture de la bonne zone, refus justifiés et injustifiés, confusion entre preuve et aide. Conserver les pannes comme telles. Examiner les cas individuels en français avec les étudiants.
5. **Rejouer** depuis un manifeste liant code, corpus, modèles et versions, tokenizer, index, k, prompt, sorties, candidats, budget, temps et statut. Les notebooks lisent les traces. Un juge optionnel est comparé aux humains et ses erreurs sont publiées séparément.

Les quinze questions servent à repérer les défauts et affiner le protocole. Pour revendiquer une amélioration, réserver ultérieurement de nouveaux articles et questions, séparer développement et test par article, comparer les différences appariées et quantifier leur incertitude sur un échantillon adapté.
