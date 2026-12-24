# 07 · Plan de reprise conditionné à validation

> **Note du 24 décembre 2026.** Ce document reste le constat ou la proposition d'origine. L'ordre des lots est remplacé par les six étapes du [cadrage de la V1](../cadrage-v1.md) : le prototype de surlignage passe avant l'import, et aucun développement ne se fait sur Streamlit. Voir aussi l'[ADR 0003](../adr/0003-stockage-sqlite-sans-base-vectorielle.md) (stockage), l'[ADR 0004](../adr/0004-controler-les-affirmations-par-type.md) (affirmations) et le [protocole du pilote](../evaluation/protocole-pilote.md).

**Recommandation** — Reconstruire progressivement la chaîne qui relie article, passages, réponse et mesure. Conserver le dépôt et les modules vérifiables. V1 locale, mono-utilisateur, un seul article actif. Préparer le déploiement sans déployer. Chaque lot doit donner une version démontrable. Les critères chiffrés ci-dessous sont des propositions d’acceptation.

## Ordre et critères de passage

| Lot | Dépend de | Travail à réaliser après accord | Preuve exigée pour passer au lot suivant |
|---|---|---|---|
| 0 · Décider | Validation des [arbitrages](08-questions-ouvertes.md) | Confirmer l’autorisation de reprise, choisir trois articles de ML en anglais et les relecteurs, fixer le périmètre local et la politique fournisseur. Conserver la révision auditée et inventorier les données à préserver. | Un scénario de lecture, un scénario expérimental et une liste d’exclusions approuvés. Aucune conversion automatique de données anciennes. |
| 1 · Rendre le diagnostic reproductible | 0 | Identifier le CSV et ses graphiques comme synthétiques dans une archive séparée. Retirer leur usage comme résultats. Bloquer les scores de substitution. Assurer une installation CPU verrouillée, des variables d’environnement validées, des volumes persistants, des contrôles de santé et des ports locaux. | Sur une machine neuve, installation, lint et tests passent avec un vrai stockage. Sans stockage, la tâche d’intégration obligatoire échoue clairement. Un jeu vide ou un juge indisponible ne produit aucun score RAGAS. Un arrêt suivi d’une recréation conserve le corpus. |
| 2 · Sécuriser l’identité | 1 | Distinguer recherche libre et résolution d’ID. Valider version, fichier, pages et texte. Produire un manifeste, des passages localisables et des identifiants stables. | Tester un ID nu, un ID versionné, une URL, un ID absent, un PDF illisible et un changement de version. Pour chaque succès, 100 % des passages ont un lien résolu vers le bon PDF et la bonne page. Deux imports identiques ne changent ni les clés ni le nombre de passages. Un échec préserve l’index précédent. |
| 3 · Livrer une lecture sans génération | 2 | Valider avec Streamlit le parcours étudiant en français. Montrer les extraits anglais et leur page. Séparer visuellement preuve, absence de preuve et aide de lecture. Construire dense et BM25 depuis les mêmes passages, puis fusionner avec traçabilité. | Sur deux articles, aucun résultat hors du corpus choisi. Interroger une collection absente ne crée rien. Une requête sans correspondance lexicale ne remonte pas une liste arbitraire. Le test d’interface rouvre un article après redémarrage et permet de vérifier un chiffre. |
| 4 · Établir la référence expérimentale | 2 pour annoter, 3 pour exécuter | Annoter 15 questions en français sur 3 articles anglais, dont des questions sans réponse. Mesurer le français dès le pilote et versionner les preuves anglaises. Exécuter le [protocole](04-audit-rag.md) sur le même moteur métier. Sauvegarder chaque tentative et son état. | Rendre compte des 15 cas, y compris des abstentions. Résultats exploratoires. Relancer deux fois à corpus et paramètres fixes. Expliquer tout écart de classement. Recalculer les agrégats depuis les lignes brutes, avec dénominateurs et échecs. Aucune écriture de résultats par un notebook. |
| 5 · Réintroduire la réponse assistée | 3 et 4 | Répondre en français depuis le contexte enregistré, rattacher chaque affirmation aux citations anglaises et isoler l’aide pédagogique. Prévoir un mode extraits et une panne du fournisseur. | Sur les contrôles ci-dessous, aucune fausse attribution de chiffre, aucune citation inconnue et aucune panne affichée comme réponse. Une question sans preuve déclenche une abstention. Mesurer aussi les refus injustifiés sur les cas positifs. |
| 6 · Décider de l’extension | 5 | Faire tester le parcours par des étudiants lisant hors de leur spécialité. Examiner les confusions entre les trois blocs. Valider le nouveau parcours avant tout retrait de Streamlit. Comparer les alternatives de stockage et de modèle seulement si une limite a été mesurée. | Décision argumentée de conserver, simplifier ou étendre. Une amélioration doit se maintenir sur des articles tenus à l’écart, à budget comparable. Si le résultat est incertain, garder l’option la plus simple. |

## Jalons transversaux obligatoires

- **Dès le lot 1.** Figer versions et dépendances. Rendre obligatoires lint, typage, tests unitaires et intégration sur stockage réel. Construire les images Docker en CI, sans déploiement. L’échec d’une dépendance requise ne doit pas se transformer en test ignoré.
- **Après le lot 2, avant la migration UI.** Prototyper le surlignage avec React + TypeScript + Vite + PDF.js. Sur PDF fixe, contrôler page, extrait exact et stabilité au zoom, y compris une phrase multilignes, des occurrences répétées et une cellule de tableau. Si une mauvaise zone est mise en évidence, revoir la localisation avant de confirmer la cible.
- **À partir du lot 3.** Rendre obligatoire en CI un parcours complet sur le PDF fixe local, de l’import à la preuve. À la migration, ajouter les contrôles frontend de types, navigation et surlignage. Vérifier également l’absence de preuve. Aucune étape obligatoire ne dépend d’arXiv ni d’un LLM distant.
- **Avant retrait de Streamlit.** Valider le nouveau parcours avec des étudiants, y compris la distinction preuve, absence de preuve et aide, le retour au PDF et la réouverture après redémarrage. Conserver Streamlit tant que ces conditions ou la validation du prototype manquent.
- **Avant livraison locale.** Tester le README sur machine propre, consigner le résultat et les versions. Livrer architecture, ADR, protocole d’évaluation et limites connues. Vérifier construction des images, états de santé, persistance après recréation et absence de déploiement automatique.

## Cas de régression à figer avant les travaux

| Cas issu de l’audit | Vérification automatisable | Vérification humaine |
|---|---|---|
| `1706.03762` présent dans la bibliographie de `2511.05535v1` | L’ID résolu appartient à la famille demandée. Pour `1706.03762v7`, vérifier version et empreinte du PDF de contrôle. | Ouvrir la première page et vérifier titre et auteurs. |
| Tableau 2, page 8 | Les extraits associés conservent les en-têtes et la ligne pertinente, ou signalent une structure incertaine. | Distinguer 23,75 pour ByteNet et 28,4 pour Transformer (big), anglais → allemand. |
| Anglais → français | La trace distingue résumé, tableau 2 et corps de la section 6.1. | Reconnaître la divergence 41,8 / 41,0 sans inventer d’explication. |
| Échauffement et GPU | La page 7 et les localisateurs des passages sont présents. | Relier 4 000 aux étapes d’échauffement et P100 au matériel. |
| Eau consommée par le cluster | La question négative est conservée dans les statistiques. | Refuser une quantité non documentée. Ne pas conclure que la consommation est nulle. |
| Incident modèle, juge ou stockage | Tester les erreurs réelles en environnement isolé et vérifier les statuts. | L’écran permet de distinguer indisponibilité, absence de preuve et résultat partiel. |

Ces cas font désormais partie du développement. Ils ne peuvent servir à revendiquer une performance finale sur données inédites.

## Stratégie de livraison et de retour arrière

1. **Conserver les originaux.** Vérifier les sauvegardes et la possibilité de les relire. Écrire dans un nouvel espace versionné. Comparer nom de collection, ID effectif du PDF et métadonnées avant toute reprise.
2. **Comparer en parallèle.** Sur les mêmes fichiers, comparer extraction, couverture, recherche et temps de réponse ancien/nouveau. Enregistrer les divergences au niveau du passage. Une reproduction de l’ancien classement n’est pas à elle seule une réussite.
3. **Basculer après vérification.** Référencer la version validée du catalogue. En cas d’écart, restaurer le pointeur précédent et garder les artefacts du diagnostic. Toute suppression de données est une décision distincte.
4. **Maintenir deux niveaux de tests.** À chaque changement, tests déterministes sur petits PDF autorisés, index réel et modèles locaux épinglés. À cadence séparée et facultative, import arXiv réel et fournisseur optionnel avec budget défini. Publier séparément les tests ignorés, les défaillances externes et les régressions.
5. **Garder le pilote local** jusqu’au contrôle des accès, à la séparation des corpus, aux limites de ressources, à la revue des dépendances et à la confirmation de la politique de données.

**Point d’arrêt recommandé après le lot 3.** Si les utilisateurs n’arrivent pas à retrouver la preuve dans le PDF, poursuivre l’extraction et la navigation avant d’ajouter la génération.
