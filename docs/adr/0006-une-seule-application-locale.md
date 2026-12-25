# Servir l'API et l'interface depuis une seule application locale

Statut : accepté, 25 décembre 2026.

Aplomb est un outil pour une personne, sur sa machine. L'ancien projet demandait trois services (API, Streamlit, Chroma). La V1 en demande un seul.

- **Un processus, un port.** FastAPI sert l'API sous `/api` et l'interface React déjà construite. Les ordres `python -m aplomb` et l’image Docker lancent la même chose. Compose démarre encore l’ancien projet : il basculera en même temps que l’ancien code sera retiré. Rien n'écoute hors de `127.0.0.1`.
- **Un paquet Python, `aplomb/`, et une interface, `web/`.** L'ancien code (`app/`, `frontend/`) reste en place jusqu'à ce que l'étape 4 le remplace, puis il est supprimé.
- **Les imports passent par une file dans le processus**, un à la fois. arXiv demande des requêtes espacées, donc une file de tâches externe n'apporterait rien. Rien n'est enregistré avant la fin de tous les contrôles : un arrêt pendant un import ne laisse pas d'article à moitié lu, et le lecteur est invité à relancer.
- **Le PDF est lu dans un processus séparé.** Il vient du réseau et passe par du code natif. Ce processus a une durée limitée, peut être tué par une annulation et ne fait pas tomber l'application.
- **Un verrou réserve la bibliothèque à une seule application.** Deux applications lancées sur le même dossier effaceraient chacune les fichiers de l’autre.
- **Le navigateur vérifie l'empreinte SHA-256 du PDF** avant de l'afficher. Des surlignages posés sur un autre fichier seraient faux.

## Protection de l'adresse locale

Un site ouvert dans le même navigateur peut tenter d'appeler `127.0.0.1`. L'application refuse donc toute requête dont l'en-tête `Host` n'est pas local, et tout appel à l’API qui vient d’une autre page. Elle n'active pas CORS. Une politique de contenu (CSP) empêche l'interface de charger quoi que ce soit hors d'elle-même.

## Considered Options

- **Deux conteneurs, API et serveur web** : rejeté. Deux ports et une configuration de plus, sans gain pour une seule personne.
- **Charger PDF.js ou les polices depuis un CDN** : rejeté. L'application doit marcher sans réseau.
- **Garder les imports en cours dans SQLite** : rejeté pour la V1. Reprendre un téléchargement interrompu coûte plus que le relancer.
