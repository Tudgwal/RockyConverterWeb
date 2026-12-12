# Spec Delta

## Purpose

Garantir que l'application tourne sur des versions de Django et de ses dépendances qui reçoivent encore des correctifs de sécurité.

## ADDED Requirements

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
Le système MUST NOT déclarer de dépendance qui n'est importée nulle part dans le code applicatif.

#### Scenario: Revue des requirements
- **WHEN** on cherche l'import de chaque paquet de `requirements.txt` dans le code
- **THEN** chaque paquet est importé au moins une fois
