# Tasks

## 1. Préalable

- [x] 1.1 Vérifier que les tests de `harden-album-handling` (groupe 1) existent et passent. Vérif : `python manage.py test` vert.

## 2. Montée de version

- [x] 2.1 Django 5.0 → 5.1 : lancer les tests avec `python -Wd`, corriger les dépréciations. Vérif : tests verts, aucun `RemovedInDjango` dans la sortie.
- [x] 2.2 Django 5.1 → 5.2 LTS, même procédure. Vérif : idem.
- [x] 2.3 Mettre à jour Pillow, python-dotenv, Gunicorn (≥ 22.0), psycopg2-binary. Vérif : tests verts, conversion d'un album de 40 photos par le worker en dev, démarrage Gunicorn avec `gunicorn.conf.py`.
- [x] 2.4 Retirer `django-cache-memoize` de `requirements.txt` et `check_dependencies.py` (et la vérification ImageMagick, obsolète depuis le passage à Pillow). Vérif : `python check_dependencies.py` OK.

## 3. Contrôles

- [x] 3.1 `python manage.py check --deploy` avec `DEBUG=False`. Vérif : aucune erreur.
- [x] 3.2 `pip-audit -r requirements-production.txt`. Vérif : aucune vulnérabilité.
- [x] 3.3 Mettre à jour la section Technologies du README. Vérif : relecture.
