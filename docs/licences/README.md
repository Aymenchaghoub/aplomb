# Inventaire des licences

Relevé du 25 décembre 2026. Aplomb est publié sous [AGPL 3.0](../../LICENSE), selon l'[ADR 0005](../adr/0005-licence-agpl.md).

> C'est une lecture technique, pas un avis juridique.

**Aucune licence incompatible avec l'AGPL 3.0 n'a été trouvée dans ce qu'Aplomb installe et livre.** Les deux composants à risque du relevé précédent, `regex` et Intel MKL (dans PyTorch), sont partis avec l'ancien code. Aucune image n'est distribuée : chacun construit la sienne.

## Paquets

- [Python](paquets-python.md) : 38 lignes, dont 4 paquets du Python de base.
- [Interface](paquets-web.md) : 42 paquets, dont 6 livrés au navigateur.

La licence est celle que le paquet déclare. Elle n'est ni corrigée ni complétée. Sans déclaration ni fichier de licence, elle serait marquée « Inconnue » : aucun paquet n'est dans ce cas.

La licence déclarée ne couvre pas toujours le code tiers inclus dans un paquet. Points contrôlés :

| Élément inclus | Dans | Licence | Source |
|---|---|---|---|
| Intel MKL | `onnxruntime` 1.24.3 | Absent | Cité dans `ThirdPartyNotices.txt`, mais aucune trace dans les fichiers `.so` |
| OpenBLAS, libgfortran, libquadmath | `numpy` 2.4.3 | Expression du paquet | Métadonnées de `numpy`. La licence de chaque fichier n'a pas été relue |
| OpenJPEG, JBIG2, qcms, QuickJS (WebAssembly) | `pdfjs-dist` | BSD et MIT | Fichiers `LICENSE_*` du dossier `wasm` |
| Tables de caractères (Adobe) | `pdfjs-dist` | BSD | `cmaps/LICENSE` |
| Profil de couleur | `pdfjs-dist` | CC0 1.0 | `iccs/LICENSE` |
| Polices Foxit | `pdfjs-dist` | BSD | `standard_fonts/LICENSE_FOXIT` |
| Polices Liberation Sans | `pdfjs-dist` | GPL 2 avec exceptions | **Non livrées par Aplomb.** Le script `web/scripts/copy-assets.mjs` les écarte, et une police du système les remplace |

L'interface construite contient le texte des licences des paquets livrés, dans `licences/` et `pdfjs/`.

## Modèles

Aucun modèle n'est livré. Aplomb télécharge ces deux-là ensemble depuis l'interface, après accord, et vérifie leur empreinte.

| Modèle | Révision | Licence | Source |
|---|---|---|---|
| `intfloat/multilingual-e5-small` | `614241f` | MIT | [Fiche](https://huggingface.co/intfloat/multilingual-e5-small) |
| `cross-encoder/mmarco-mMiniLMv2-L12-H384-v1` | `1427fd6` | Apache 2.0 | [Fiche](https://huggingface.co/cross-encoder/mmarco-mMiniLMv2-L12-H384-v1) |

## Polices et textes

| Élément | Où | Licence | Source |
|---|---|---|---|
| Literata, Familjen Grotesk | Interface | OFL 1.1 | `LICENSE` des paquets `@fontsource` |
| Archivo, Familjen Grotesk, Literata | Maquettes | OFL 1.1 | Texte en tête du fichier des maquettes |
| Latin Modern | PDF de test | GUST Font License | [README du PDF](../../tests/fixtures/pdf/README.md) |
| Définitions du glossaire | Interface | Rédigées pour Aplomb d'après Google (CC BY 4.0), Wikipédia (CC BY-SA 4.0), OpenAI Spinning Up (MIT) et Hugging Face (Apache 2.0) | Chaque terme cite sa page |

## Autres éléments

| Élément | Version | Licence | Source |
|---|---|---|---|
| React et ReactDOM, dans les maquettes | 18.3.1 | MIT | En-tête des fichiers |
| `dc-runtime`, dans les maquettes | Non relevée | **Inconnue** | Aucune licence dans le fichier |
| Image de base `python:3.11-slim` | Python 3.11.18, Debian 13.8 | Non relevée | Les 87 paquets Debian ne sont pas inventoriés |

## Refaire le relevé

```bash
docker build --tag aplomb:releve .
docker run --rm --interactive --entrypoint python aplomb:releve - < docs/licences/releve.py
cd web && npm ci && node ../docs/licences/releve-web.mjs
```

Les autres tableaux sont tenus à la main.
