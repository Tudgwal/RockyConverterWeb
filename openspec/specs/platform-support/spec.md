# platform-support Specification

## Purpose

Garantir que l'application tourne sur des versions de Django et de ses dépendances qui reçoivent encore des correctifs de sécurité.

## Requirements

### Requirement: Version LTS de Django
Le système SHALL fonctionner sur Django 5.2 LTS, épinglé dans `requirements.txt`.

#### Scenario: Installation propre
- **WHEN** on installe `requirements-production.txt` dans un venv Python 3.12 neuf
- **THEN** `python manage.py check --deploy` ne remonte aucune erreur
- **AND** `python manage.py test` passe

### Requirement: Dépendances sans faille connue
Le système MUST NOT épingler une version de dépendance affectée par une faille publiée et corrigée dans une version compatible.

#### Scenario: Audit des dépendances
- **WHEN** on lance `pip-audit -r requirements-production.txt`
- **THEN** aucune vulnérabilité n'est remontée

### Requirement: Pas de dépendance inutilisée
Le système MUST NOT déclarer de dépendance inutilisée : chaque paquet est importé par le code, ou chargé par la configuration (moteur de base de données) ou le déploiement (serveur WSGI).

#### Scenario: Revue des requirements
- **WHEN** on cherche l'usage de chaque paquet de `requirements.txt` et `requirements-production.txt`
- **THEN** chaque paquet est importé par le code, ou référencé par `settings.py`, `gunicorn.conf.py` ou les fichiers systemd
