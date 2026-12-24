# 02 · Journal d’exécution locale

**24 décembre 2026 · Fedora 45 KDE · commit `3a1bc52`.** Commandes principales regroupées par étape, chemins abrégés et variables non sensibles. Les résultats décrivent les exécutions déjà faites. Aucun service d’audit ne reste en marche.

## 1. Découverte et isolation

Recherche par nom et URL dans les configurations Git locales avant tout clonage. Copie déjà présente, sans changement local. Aucun nouveau clone du projet. Les opérations suivantes ont été exécutées dans ce dépôt.

```bash
git status -sb
git rev-parse --show-toplevel --is-shallow-repository
git ls-remote origin HEAD
git ls-remote --heads --tags origin
git fetch --unshallow origin
git log --all --format='%h %as %s'
git rev-list --count HEAD
git fsck --no-progress --no-dangling
git ls-files | xargs -d '\n' wc -l
cat /etc/os-release
uname -a
free -h
df -h . /tmp
uv python list --only-installed
docker compose version
ollama list
```

Hôte x86-64, noyau 7.3.9-300.fc45, Ryzen 7 7735U, 16 processeurs logiques, Radeon intégrée, environ 30,6 Gio de RAM, swap 8 Gio déjà presque saturée au départ, environ 501 Gio disponibles sur le volume utilisateur. SELinux Enforcing. Git 2.56.1, uv 0.13.14, Python système 3.15.3, Node 22.23.2, npm 10.9.8, Docker 29.10.2, Compose 5.8.1, Podman 6.2.1, Ollama 0.34.4.

Répertoire de preuves privé **`<cache-audit>`** désigné par `$A`, dépôt d’origine par `$R`. Les répertoires `src`, `compose` et `fixed` ont été initialisés depuis `git archive HEAD`. Pas de copie d’un fichier de secrets. Le script local `$A/env` positionne l’environnement, les caches et les ports. Les commandes ci-dessous décrivent cette exécution. Pour rejouer, créer une **nouvelle** copie afin de préserver les traces et les index.

```bash
git archive HEAD | (mkdir "$A/src" && cd "$A/src" && tar xf -)
cd "$A/src"
uv python install --install-dir "$A/py" --no-bin 3.11
export UV_PYTHON_INSTALL_DIR="$A/py" UV_CACHE_DIR="$A/uvcache"
uv lock --check
uv sync --frozen
source "$A/env"
uv pip check
uv pip freeze > "$A/freeze"
python -m compileall -q app tests frontend
ruff check .
ruff format --check .
```

Python 3.11.18 installé sans changer le Python système. Verrou valide, 192 paquets résolus, 190 installés et compatibles selon uv. Préparation initiale 9 min 32 s, installation 2,94 s. Environnement de 7,7 Gio dont 4,3 Gio pour `nvidia` et 1,7 Gio pour `torch`. Compilation et lint réussis, 34 fichiers formatés. Aucun vérificateur de types configuré dans le projet. Un environnement auxiliaire `lean` créé par `uv sync --frozen` avec exclusions Torch, Triton, CUDA et NVIDIA a permis de lancer les premiers contrôles pendant le téléchargement. Les résultats pytest ci-dessous sont ceux de l’environnement complet.

**Variables.** Aucun `.env` dans la copie initiale. Aucun jeton Hugging Face ni clé OpenAI ou LangChain disponible dans l’environnement vérifié. Les valeurs des secrets n’ont pas été affichées. Ports locaux `CHROMA_HOST=127.0.0.1`, `CHROMA_PORT=8000`, `API_BASE_URL=http://127.0.0.1:8001`. Traçage LangChain désactivé. Caches HF, NLTK et tiktoken dédiés. Poids MiniLM téléchargés depuis le dépôt public, sans jeton. Des messages PostHog de signature incompatible sont apparus même avec la télémétrie désactivée. Aucun envoi effectif déduit de ces journaux.

## 2. Services et tests

```bash
chroma run --host 127.0.0.1 --port 8000 --path "$A/chromadata"
uvicorn app.api.main:app --host 127.0.0.1 --port 8001
streamlit run frontend/streamlit_app.py --server.address=127.0.0.1 --server.headless=true --server.port=8501
pytest tests/ -v -rs --tb=short
CHROMA_PORT=18000 pytest tests/ -v -rs --tb=short
CHROMA_PORT=29875 pytest tests/ -v -rs --tb=short
```

Les trois services ont été lancés en processus distincts. OpenAPI, heartbeat Chroma et `/_stcore/health` Streamlit ont répondu. Aucun mock ajouté. Les doublures préexistantes sont détaillées dans [03](03-audit-technique.md).

| Configuration | Résultat observé | Trace dans le répertoire privé |
|---|---|---|
| Chroma local 0.5.23 | 16 réussis en 10,03 s puis 6,02 s | `pytest1`, `pytest2` |
| Chroma de Compose, image latest | 15 réussis, 1 échec en 6,00 s. `KeyError: '_type'` dans le test dense à la création de collection | `pytest3` |
| Port sans serveur | 15 réussis, 1 ignoré en 5,73 s. Le test d’intégration ignore le serveur absent | `pytest_absent` |

Cinq avertissements de dépréciation SWIG sur chaque passage. Le test isolé de l’environnement allégé a aussi échoué face à `latest` et réussi sur le port 28000 avec le serveur 0.5.23.

## 3. Parcours métier sans modification

Extraits équivalents des appels HTTP de `$A/checkapi.sh 8001`, puis contrôles complémentaires avec `$A/api_more.py`. Les réponses JSON et journaux sont conservés dans le répertoire privé.

```bash
base=http://127.0.0.1:8001/api/v1
curl -sS "$base/collections"
curl -sS -X POST "$base/ingest"
curl -sS "$base/ingest" --json '{"arxiv_id":"1706.03762","chunking_strategy":"token","chunk_size":512}'
curl -sS "$base/chat" --json '{"question":"What BLEU score did the Transformer achieve on WMT 2014 English-to-German?","collection_name":"arxiv-1706-03762","retriever_type":"dense","k":3}'
```

| Contrôle | Résultat |
|---|---|
| Liste initiale, corps absent, import | Liste vide, 422, puis 200 en 10,43 s avec 26 passages. Le JSON sauvegardé indique `2511.05535v1`. |
| Même question avec les trois moteurs | Dense 200, indices 13, 10, 11 du mauvais article. Sparse 200, zéro source. Hybrid 200, mêmes indices et distances que dense. Aucun score BM25. |
| Génération | L’adaptateur `langchain-huggingface 0.1.2` appelle une méthode absente de `huggingface-hub 0.36.2`. `AttributeError: 'InferenceClient' object has no attribute 'post'`. Réponse de secours explicite en texte, sans indicateur machine. |
| Frontend | Navigateur intégré indisponible. Serveur réel contrôlé par HTTP. Test fonctionnel du script avec `streamlit.testing.v1.AppTest`, formulaire vide puis ID, bouton, chat et sources contre API réelle. Succès affiché, source étrangère et page N/A. Aucune validation visuelle dans un navigateur. |
| Cas limites | Question blanche 200 sans source. Type inconnu et k nul 500. Collection inexistante créée à la lecture. Évaluation HTTP 404. |
| Index lexical contrôlé | Après le constat d’absence, copie de l’index réel de 92 passages dans le chemin BM25 attendu de la copie isolée. L’hybride mélange les deux articles. Sur une collection vide, requête sparse « warmup » avec trois scores nuls mais trois extraits. |

## 4. Contrôle du bon article et de la génération

```bash
curl -sSfL --max-time 40 https://arxiv.org/pdf/1706.03762v7 -o "$A/attention.pdf"
pdfinfo "$A/attention.pdf"
pdftotext -layout "$A/attention.pdf" "$A/attention.txt"
sha256sum "$A/attention.pdf" "$A/fixed/data/raw/"*.pdf
PYTHONPATH=. HF_HUB_OFFLINE=1 python -u "$A/probe.py"
PYTHONPATH=. python "$A/ragas.py.test"
python -u "$A/localgen.py"
```

**Une seule correction applicative de contrôle, en dehors du dépôt.** Dans `$A/fixed/app/ingestion/arxiv_loader.py:64`, remplacer `query=query` par `id_list=[query]` pour tester le parcours sur le bon PDF. Le dossier `src` est resté sur le code original. Second serveur Chroma isolé sur 28000 et API de contrôle sur 28001. La variante est limitée aux ID et n’est pas une correction générale du chargeur.

- `$A/ui2.py` via AppTest sur cette API, import du bon PDF et 23 passages. Le bouton d’évaluation retourne `No module named 'app'` dans ce contexte sans racine applicative dans le chemin Python. L’image frontend ne contient pas non plus ce module.
- Empreintes identiques du contrôle direct et du téléchargement exact, `bdfaa68d8984f0dc02beaca527b76f207d99b666d31d1da728ee0728182df697`. Pour le mauvais PDF, `4d45f339af969f4ad4cc52b2a4fec2a5a087eafa52d2f96fa89185ad0fb42adc`.
- Cinq passages demandés sur le bon article. Le premier, indice 11, contient « 28.4 » à la position 711. Le texte de secours limité à 500 caractères et l’aperçu limité à 300 ne montrent pas ce nombre. Liste et suppression vérifiées uniquement sur une collection vide créée pour le contrôle.
- Évaluateur standard sans clé du juge, erreur OpenAI puis substitution lexicale. Expérience supplémentaire de génération sur quatre questions via le modèle local déjà présent Gemma 3 4B, hors endpoint du dépôt. Détails et résultats dans [04](04-audit-rag.md).

## 5. Benchmark, notebooks et dépendances

```bash
make benchmark
cmp results/benchmark_results.csv "$R/results/benchmark_results.csv"
sha256sum results/*.csv "$R"/results/*.csv
uv export --frozen --no-hashes --no-emit-project -o "$A/requirements.txt"
pip-audit --disable-pip --no-deps --progress-spinner off -r "$A/requirements.txt" --format json --output "$A/advisories.json"
```

- Benchmark lancé dans la copie uniquement. 72 lignes, comparaison binaire identique, SHA-256 `9ba0a7cacc63e9ac7983f96189c8d97d79b8f6246443f1efb2622ff28c007b7d`. Modifier uniquement la référence donnée à `_build_rows` ne change aucune valeur.
- `import IPython` échoue dans l’installation verrouillée. Outils isolés via `uv tool install --python 3.11 --with nbclient --with ipykernel nbconvert`. Trois exécutions dans l’environnement allégé complété par le chemin Python de cet outil, avec `jupyter-nbconvert --execute --to notebook --ExecutePreprocessor.timeout=150 --ExecutePreprocessor.kernel_name=python3 --output-dir="$A" fichier.ipynb`. Toutes ont terminé avec le code 0. Le notebook 01 retrouve le mauvais article. Le 02 produit 20 pages, 81 passages récursifs, 70 par phrases et 35 par tokens sur ce papier. Le 03 retrouve le maximum synthétique 0,8396.
- pip-audit 2.10.1 installé dans le même espace d’outils séparé. 190 paquets analysés. Détails et limites dans [03](03-audit-technique.md). Contrôle complémentaire des 19 versions applicatives par métadonnées PyPI.

## 6. Docker Compose

Dans `$A/compose`, `docker compose -p arxivauditjjjd config -q` échoue faute de `.env`. Création d’un fichier vide dans cette copie. Surcharge `local.yml` des seuls ports avec `!override` pour limiter les trois publications à 127.0.0.1, ports 18000, 18001 et 18501. Aucun secret injecté.

```bash
export COMPOSE_PROJECT_NAME=arxivauditjjjd COMPOSE_FILE=docker-compose.yml:local.yml
docker compose config -q
docker compose --progress plain up -d --build
docker compose up -d --no-build chroma
docker compose up -d --no-deps --no-build frontend
docker compose exec -T frontend python -c "import importlib.util,streamlit;print(streamlit.__version__,importlib.util.find_spec('app'))"
```

Les deux démarrages ciblés ont eu lieu pendant la construction de l’API. Streamlit 1.69.0, santé OK, module app absent. Chroma `sha256:1e0b73a187a28757c572acba508c46f48c9e8b0acaf5c20e6d95cdedce1acdf6` annonce `/data`, volume monté sur `/chroma/chroma`. Version renvoyée par `/api/v2/version` égale à `1.0.0`, heartbeat v1 en 410. L’échec concret du client est la désérialisation de la configuration en v2. Les deux observations sont distinctes.

**Validation Compose incomplète.** L’étape de dépendances API s’est terminée, les copies aussi. Construction interrompue sur demande à l’export des couches. Le conteneur API n’a pas démarré. Aucun parcours complet ni test de recréation de volume démontré sous Compose. La surcharge de production a été lue uniquement.

## 7. Fin des essais

Sous forte pression mémoire, GTE-large et le juge RAGAS local avaient terminé avant l’instruction d’arrêt. Ils sont classés **non concluants**. Poids BGE-M3 téléchargés, benchmark **non exécuté**. Aucun classement de vitesse tiré de ces exécutions.

Arrêt ciblé des processus Uvicorn, Streamlit, Chroma et du build Compose. `docker compose stop --timeout 6` sur le projet d’audit. Les deux conteneurs sont sortis avec le code 0. Vérification des ports libres, des processus terminés et de `ollama ps` vide. Le service Ollama préexistant a été laissé en place. Aucun nettoyage de volume, de données utilisateur ou de caches. L’espace de travail privé conservé occupe environ 20 Gio, hors stockage Docker. Aucun push.

## 8. Outillage local demandé

Installation à la racine du dépôt des 27 compétences publiées par le [manifeste de Matt Pocock](https://github.com/mattpocock/skills/blob/688f28b1fffc493a91d0d92f4a41ec1a8a853194/.claude-plugin/plugin.json), version 1.3.2. Répertoire Codex `.agents/skills`, liens relatifs depuis `.claude/skills`. Vérification des fichiers par comparaison avec la révision source et des 27 chemins vers SKILL.md. Exclusions locales sous `.git/info/exclude`. Aucune configuration globale modifiée. Les compétences expérimentales absentes du manifeste ne font pas partie de cette installation. Aucun lancement du questionnaire de configuration.
