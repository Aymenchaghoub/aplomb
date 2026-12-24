# Ancien benchmark : scores synthétiques

> ⚠️ **Aucun score de ce dossier n'est une mesure.** Ne les cite pas et ne compare rien avec.

Le script calcule chaque score en hachant le nom de la métrique, la question et les paramètres, puis le ramène entre 0,5 et 0,9. Il ne lance ni recherche, ni encodeur, ni modèle. RAGAS n'est jamais appelé, même si les colonnes portent les noms de ses métriques.

| Fichier | Contenu |
|---|---|
| `run_benchmark.py` | Le script qui fabrique les scores |
| `test_dataset.py` | La lecture des questions, utilisée seulement par ce script |
| `scores_synthetiques.csv` | Sa sortie, anciennement `results/benchmark_results.csv` |
| `03_ragas_results_viz.ipynb` | Des graphiques tirés de ce fichier. La bande rouge de l'image a été ajoutée à l'archivage |

Le constat vient de l'[audit du système RAG](../../docs/audit/04-audit-rag.md). Pour le reproduire depuis la racine du dépôt :

```bash
uv run python archive/benchmark-synthetique/run_benchmark.py
```

La commande réécrit le CSV à l'identique : c'est la preuve que les scores ne dépendent d'aucune mesure.
