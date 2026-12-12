# Proposal

## Why

- Django 5.0 n'est plus supporté depuis avril 2025 : plus aucun correctif de sécurité.
- Gunicorn 21.2.0 a une faille de request smuggling connue, corrigée en 22.0.
- Pillow 10.4.0 a plusieurs versions majeures de retard.
- `django-cache-memoize` est déclaré mais n'est utilisé nulle part dans le code (seulement listé dans `check_dependencies.py`).
- Les en-têtes de `settings.py` et `urls.py` citent Django 5.2 alors que `requirements.txt` épingle 5.0.

## What Changes

- Passer à Django 5.2 LTS (supporté jusqu'en avril 2028).
- Mettre à jour Pillow, Gunicorn (≥ 22.0), python-dotenv et psycopg2-binary vers leurs dernières versions compatibles.
- Retirer `django-cache-memoize` de `requirements.txt` et de `check_dependencies.py`.
- Corriger les avertissements de dépréciation remontés par les tests.

## Capabilities

### New Capabilities

- `platform-support`: versions supportées du framework et des dépendances.

### Modified Capabilities

Aucune.

## Impact

- Fichiers : `requirements.txt`, `requirements-production.txt`, `check_dependencies.py`, éventuellement `settings.py`.
- Dépend de `harden-album-handling` tâche 1 : les tests doivent exister avant la montée de version.
- Déploiement : `pip install -r requirements-production.txt` puis `migrate` sur le serveur.
