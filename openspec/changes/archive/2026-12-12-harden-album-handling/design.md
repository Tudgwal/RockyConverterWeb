# Design

## Context

Les conversions durent plusieurs minutes et consomment beaucoup de mémoire. Elles tournent aujourd'hui dans un thread daemon du worker Gunicorn qui a reçu la requête. Gunicorn recycle ce worker après 100 requêtes ou au redémarrage du service, ce qui tue le thread sans mettre à jour le statut.

Les chemins disque sont dérivés du nom saisi par l'utilisateur, filtré seulement sur `/` et `\`.

## Goals / Non-Goals

**Goals:**

- Aucune action utilisateur ne peut lire, écrire ou supprimer hors de `MEDIA_ROOT/albums/`.
- Une conversion survit au recyclage des workers web.
- Un album n'est jamais bloqué indéfiniment en `converting`.
- Le téléchargement d'un album de plusieurs Go ne charge pas le ZIP en RAM.

**Non-Goals:**

- Introduire Celery, Redis ou un broker externe.
- Exécuter plusieurs conversions en parallèle.
- Migrer les dossiers existants vers le nouveau schéma de nommage.

## Decisions

### File de tâches en base plutôt que Celery

`Album.conversion_status = 'queued'` sert de file. La commande `manage.py run_jobs` boucle : elle prend l'album `queued` le plus ancien, le passe en `converting` dans une transaction, le convertit, puis met à jour le statut. Un service systemd la relance si elle meurt.

Raison : SQLite suffit, aucune dépendance ajoutée, un seul process à superviser. Le même worker traitera l'export Google Drive (change `add-google-drive-export`).

Alternative écartée : Celery + Redis. Trop lourd pour une troupe et une seule machine.

### Reprise au démarrage

Au démarrage, `run_jobs` passe en `error` tout album resté en `converting`. Le message indique que la conversion a été interrompue. L'utilisateur peut relancer.

### Dossier par id

Les nouveaux albums sont stockés dans `MEDIA_ROOT/albums/<id>/`. Le champ existant `old_path` garde ce chemin : pas de nouveau champ, et les albums existants gardent leur `old_path` actuel. Le nom d'album devient un libellé libre.

Toute opération disque passe par une fonction `safe_album_path(path)` qui résout le chemin et vérifie qu'il est sous `MEDIA_ROOT/albums/`. Sinon elle lève une erreur.

### Extraction d'archives

- TAR : `tar.extractall(path, members=..., filter='data')`. Disponible en Python 3.12.
- ZIP : vérifier pour chaque membre que le chemin résolu reste sous le dossier cible avant extraction.

### Téléchargement en streaming

Le ZIP est écrit dans un fichier temporaire anonyme (`tempfile.TemporaryFile`) avec `ZIP_STORED` : les JPEG sont déjà compressés. Le fichier n'a pas de nom sur disque ; il disparaît quand `FileResponse` le ferme, même si le client coupe le téléchargement.

### Propriétaire

`Album.owner = ForeignKey(User, null=True, on_delete=CASCADE)`. Les vues filtrent sur `owner=request.user` et renvoient 404 sinon. Les albums sans propriétaire (créés avant la migration) sont visibles des comptes `is_staff` uniquement.

## Risks / Trade-offs

- Un seul worker : les conversions s'enchaînent en série. Acceptable pour l'usage actuel.
- Le polling du worker (toutes les 2 s) ajoute une requête SQL périodique. Négligeable.
- Changement de comportement visible : les utilisateurs ne voient plus les albums des autres.

## Migration Plan

1. Migration : ajouter `owner` (nullable), ajouter le statut `queued`.
2. Déployer le code et le service `rockyconverter-worker`.
3. Rollback : arrêter le worker, redéployer l'ancienne version. Les colonnes ajoutées sont ignorées par l'ancien code. Les albums en `queued` sont à remettre en `pending` manuellement.

## Open Questions

- Faut-il attribuer les albums existants à un utilisateur précis plutôt qu'aux seuls comptes staff ?
