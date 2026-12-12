# Tasks

## 1. Filet de tests (avant toute modification)

- [x] 1.1 Configurer les tests : `MEDIA_ROOT` temporaire par test, `SECRET_KEY` de test. Vérif : `python manage.py test` passe sur le code actuel.
- [x] 1.2 Tester upload photos + ZIP + TAR, conversion, téléchargement, suppression sur le comportement actuel. Vérif : tests verts sur `main`.

## 2. Stockage et chemins

- [x] 2.1 Ajouter `Album.owner` et le statut `queued` + migration (`old_path` sert de dossier, pas de nouveau champ). Vérif : `makemigrations --check` propre ; `migrate` sur une copie de la base de prod reste à faire au déploiement.
- [x] 2.2 Écrire `safe_album_path()` et l'utiliser pour toute écriture/suppression. Vérif : test album `..` ne supprime rien hors `albums/`.
- [x] 2.3 Stocker les nouveaux albums dans `albums/<id>/`. Vérif : test deux albums homonymes.
- [x] 2.4 Extraction TAR avec `filter='data'`, ZIP avec contrôle de chemin. Vérif : tests archives malveillantes (`../`, chemin absolu, symlink).

## 3. Worker de conversion

- [x] 3.1 Créer `converter/jobs.py` (conversion extraite des vues) et la commande `run_jobs`. Vérif : test qui lance une itération du worker sur un album `queued`.
- [x] 3.2 Remettre en `error` les albums `converting` au démarrage. Vérif : test dédié.
- [x] 3.3 La vue `convert` met en file et ne lance plus de thread. Vérif : test `NoThreadTests` (aucun `threading` dans `converter/`).
- [x] 3.4 Ajouter `rockyconverter-worker.service`, l'intégrer à `install.sh` et `uninstall.sh`. Vérif : service installé sur le serveur le 2026-12-12 ; conversion de bout en bout validée en prod (album passé de « Dans la file » à « Converti »).

## 4. Téléchargement

- [x] 4.1 ZIP sur disque (`ZIP_STORED`) servi par `FileResponse`, fichier anonyme (`TemporaryFile`) supprimé à la fermeture. Vérif : test ZIP valide + aucun fichier restant dans le dossier temporaire.

## 5. Accès

- [x] 5.1 Filtrer toutes les vues sur `owner`, 404 sinon ; albums sans propriétaire réservés au staff. Vérif : tests multi-utilisateurs.
- [x] 5.2 Supprimer la route `/debug/` et la vue `debug_settings`. Vérif : test 404.

## 6. Ménage

- [x] 6.1 Supprimer `converter/views/converter_backup.py` et `converter/views/converter_clean.py`. Vérif : `python manage.py check` et tests verts.
- [x] 6.2 Mettre à jour le README (worker, propriété des albums). Vérif : relecture.
