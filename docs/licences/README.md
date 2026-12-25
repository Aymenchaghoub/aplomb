# Inventaire des licences

Relevé du 25 décembre 2026. Aplomb est publié sous [AGPL 3.0](../../LICENSE), selon l'[ADR 0005](../adr/0005-licence-agpl.md).

> C'est une lecture technique, pas un avis juridique.

**Deux composants installés posent un problème avec l'AGPL 3.0 : `regex` et Intel MKL.** Ils sont gardés pour l'instant. Aucune image qui les contient n'est distribuée.

## Composants incompatibles ou à risque

### `regex` 2026.2.28

| Point | État | Source |
|---|---|---|
| Le paquet se déclare `Apache-2.0 AND CNRI-Python` | Confirmé | Métadonnées du paquet installé |
| Le code dérive du module `re` de CPython (© Secret Labs AB), sous la licence CNRI de Python 1.6 | Confirmé | `LICENSE.txt` du paquet, en-têtes de `_main.py` et `_regex_core.py` |
| Python 1.6 est classé non compatible avec la GPL | Confirmé | [Documentation Python, « History and License »](https://docs.python.org/3/license.html) |
| L'incompatibilité vaut aussi pour l'AGPL 3.0 | Déduit | Même famille de licences. La page de la FSF n'a pas pu être consultée |

Il est requis par `nltk`, `tiktoken` et `transformers`.

### Intel MKL, dans `torch` 2.10.0+cpu

| Point | État | Source |
|---|---|---|
| Intel oneAPI MKL 2024.2 est inclus dans `libtorch_cpu.so` | Confirmé | `torch.__config__.show()` et contenu du fichier |
| Le paquet `torch` ne livre aucun texte de licence pour MKL | Confirmé | Fichiers `LICENSE` et `NOTICE` de `torch` |
| Un texte Intel limite la redistribution à une copie sans modification et interdit la rétro-ingénierie | Confirmé pour ce texte | « Intel Simplified Software License », avril 2018, dans `ThirdPartyNotices.txt` d'`onnxruntime` 1.24.3 |
| Ce texte est celui qui couvre MKL 2024.2 | **Non confirmé** | Pages d'Intel non consultables pendant le relevé |
| Ces restrictions sont incompatibles avec l'AGPL 3.0 | Déduit, si ce texte s'applique | L'[AGPL](../../LICENSE) donne le droit de modifier et demande le code source |

Le fichier `ThirdPartyNotices.txt` cite MKL, mais aucun code MKL n'a été trouvé dans `onnxruntime`.

### Ce que ça change

- Construire l'image soi-même reste le mode d'installation prévu.
- Aucune image n'est distribuée, ni sur un registre ni en fichier.
- Le remplacement par `onnxruntime` et `tokenizers` sera étudié à l'étape 4, en même temps que l'encodeur.

## Paquets Python

- [Image de l'API](paquets-api.md) : 176 paquets, dont 172 dans l'environnement du projet et 4 dans le Python de base.
- [Image de l'interface](paquets-interface.md) : 39 paquets.

La licence est celle que le paquet déclare. Elle n'est pas corrigée ni complétée. Quand il ne déclare rien, ou quand il recopie un texte entier au lieu d'un nom, le début de son fichier de licence est cité. Sans fichier, la licence serait marquée « Inconnue » : aucun paquet n'est dans ce cas.

La licence déclarée ne couvre pas toujours le code tiers inclus dans un paquet. C'est ainsi que MKL n'apparaît pas dans la ligne de `torch`. Seuls ces points ont été contrôlés :

- `pyarrow` contient OpenSSL 3.5.2. L'ancienne licence OpenSSL citée dans son fichier vise les versions antérieures à la 3.
- Le fichier de licence de `torch` cite un texte NVIDIA propriétaire pour du code destiné aux GPU. Aucune trace de ce code n'a été trouvée dans `libtorch_cpu.so`.

## Modèles

Aucun modèle de langue ni encodeur n'est livré. Le code actuel télécharge ceux-ci à l'usage, sans figer leur révision. La révision indiquée est celle du jour du relevé.

| Modèle | Révision | Licence | Source |
|---|---|---|---|
| `sentence-transformers/all-MiniLM-L6-v2` | `1110a24` | Apache 2.0 | [Fiche](https://huggingface.co/sentence-transformers/all-MiniLM-L6-v2) |
| `BAAI/bge-m3` | `5617a9f` | MIT | [Fiche](https://huggingface.co/BAAI/bge-m3) |
| `thenlper/gte-large` | `4bef63f` | MIT | [Fiche](https://huggingface.co/thenlper/gte-large) |
| `mistralai/Mistral-7B-Instruct-v0.2`, appelé par une API | `f34bdf2` | Apache 2.0 | [Fiche](https://huggingface.co/mistralai/Mistral-7B-Instruct-v0.2) |
| Découpage en phrases NLTK `punkt` et `punkt_tab` | Non versionné | **Inconnue** | Aucune licence dans l'[index NLTK](https://raw.githubusercontent.com/nltk/nltk_data/gh-pages/index.xml) |
| Vocabulaire `tiktoken` | Non versionné | **Inconnue** | Aucune licence propre à ce fichier trouvée |

L'encodeur prévu, `multilingual-e5-small`, est décrit dans l'[ADR 0002](../adr/0002-recherche-francaise-par-encodeur-multilingue-local.md).

## Polices

| Police | Livrée dans | Version | Licence | Source |
|---|---|---|---|---|
| Archivo, Familjen Grotesk, Literata | Maquettes | 2.001, 2.002, 3.103 | OFL 1.1 | Texte en tête du fichier des maquettes |
| Latin Modern | PDF de test | Non relevée | GUST Font License | [README du PDF](../../tests/fixtures/pdf/README.md) |
| DejaVu | `matplotlib` 3.9.4 | 2.35 | Bitstream Vera et domaine public | `LICENSE_DEJAVU` |
| STIX | `matplotlib` 3.9.4 | 1.0.0 | STIX Font License | `LICENSE_STIX` |
| Computer Modern (BaKoMa) | `matplotlib` 3.9.4 | 1.1 | **Inconnue** | Copyright dans la police, aucun texte de licence livré |
| Métriques de 14 polices PDF (Adobe) | `matplotlib` 3.9.4 | Non relevée | Notice Adobe | `pdfcorefonts/readme.txt` |
| Autres métriques AFM | `matplotlib` 3.9.4 | Non relevée | **Inconnue** | Copyright seul, aucun texte de licence repéré |
| KaTeX | `streamlit` 1.40.2 | 1.1 | OFL | Champ de licence des fichiers `.ttf` |
| KaTeX, format `.woff2` seulement | `streamlit` 1.69.0 | Non relevée | **Inconnue** | Aucun texte livré, fichiers non lus |
| Material Symbols, Source Sans, Source Serif, Source Code | `streamlit` 1.40.2 et 1.69.0 | Non relevée | **Inconnue** | Aucun texte livré, fichiers non lus |

L'ancienne interface charge aussi Atkinson Hyperlegible et Crimson Pro depuis Google Fonts. Elles ne sont pas livrées. [Google Fonts](https://github.com/google/fonts/tree/main/ofl) les classe sous OFL.

## Autres éléments

| Élément | Version | Licence | Source |
|---|---|---|---|
| React et ReactDOM, dans les maquettes | 18.3.1 | MIT | En-tête des fichiers |
| `dc-runtime`, dans les maquettes | Non relevée | **Inconnue** | Aucune licence dans le fichier |
| Serveur Chroma, téléchargé par Compose | 0.5.23 | Non relevée dans l'image | Le client `chromadb` déclare Apache 2.0 |
| Image de base `python:3.11-slim` | Python 3.11.18, Debian 13.8 | Non relevée | Les 87 paquets Debian ne sont pas inventoriés |

## Refaire le relevé des paquets

```bash
docker build --file docker/Dockerfile.api --tag aplomb-api:releve .
docker run --rm --interactive --entrypoint python aplomb-api:releve - < docs/licences/releve.py
```

La commande affiche le tableau de [`paquets-api.md`](paquets-api.md). Remplacer `Dockerfile.api` par `Dockerfile.frontend` pour l'interface. Les autres tableaux sont tenus à la main.
