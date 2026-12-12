# Proposal

## Why

La lecture du code a révélé des risques de perte de données et de sécurité :

- Un album nommé `..` pointe vers `MEDIA_ROOT` ; sa suppression efface tout le dossier média (`converter/views/converter.py:248`, `:289`).
- Deux albums de même nom écrivent dans le même dossier et s'écrasent.
- L'extraction TAR n'utilise pas de filtre : une archive peut écrire hors du dossier cible (`converter.py:57`).
- Les conversions tournent dans des threads daemon des workers Gunicorn. `max_requests = 100` recycle les workers : une conversion en cours meurt et l'album reste bloqué en `converting`.
- Le téléchargement charge tout le ZIP en mémoire (`converter.py:337`) : risque d'OOM sur des albums de plusieurs Go.
- Chaque utilisateur approuvé voit, convertit et supprime les albums de tous les autres : aucun propriétaire.
- La route `/debug/` expose la configuration d'upload.
- `converter_backup.py` et `converter_clean.py` sont du code mort.
- `converter/tests.py` est vide : aucune régression n'est détectée.

## What Changes

- Ajouter une suite de tests sur upload, conversion, téléchargement, suppression et droits d'accès.
- Stocker chaque nouvel album dans un dossier dérivé de son id, jamais de son nom.
- Valider que tout chemin supprimé ou écrit reste sous `MEDIA_ROOT/albums/`.
- Extraire les TAR avec `filter='data'` et rejeter les membres ZIP hors du dossier cible.
- Remplacer les threads par une file de tâches en base, traitée par une commande `manage.py run_jobs` lancée comme service systemd.
- Remettre en `error` les albums bloqués en `converting` au démarrage du worker.
- Construire le ZIP sur disque et le servir en streaming (`FileResponse`).
- Ajouter un propriétaire à `Album` et restreindre chaque action au propriétaire.
- Supprimer la route `/debug/` et les fichiers morts.

## Capabilities

### New Capabilities

- `album-storage`: stockage des albums sur disque, isolation des chemins, extraction d'archives.
- `album-conversion`: exécution des conversions hors des workers web, reprise après arrêt.
- `album-download`: téléchargement ZIP en streaming.
- `album-access`: propriété des albums et contrôle d'accès.

### Modified Capabilities

Aucune : `openspec/specs/` est vide.

## Impact

- Code : `converter/views/converter.py`, `converter/models.py`, `converter/urls.py`, nouveau `converter/jobs.py`, nouvelle commande `run_jobs`.
- Base : migration ajoutant `Album.owner` (nullable) et `Album.storage_dir`. Les albums existants gardent leur `old_path`.
- Déploiement : nouveau service systemd `rockyconverter-worker.service` ; `install.sh` et `uninstall.sh` à mettre à jour.
- UX : un utilisateur ne voit plus que ses albums. Les albums existants sans propriétaire restent visibles pour les comptes staff seulement.
