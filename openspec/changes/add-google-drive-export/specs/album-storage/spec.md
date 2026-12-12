# Spec Delta

## Purpose

Identifier chaque album par la date de la séance photographiée, pour le ranger ensuite par année et par séance dans le Drive de la troupe.

## ADDED Requirements

### Requirement: Date de séance
Le système SHALL demander à l'upload la date de la séance au format `YYYY-MM-DD`, à la place d'un nom libre, et MUST refuser tout autre format. L'album prend cette date comme nom. Les albums créés avant ce champ gardent leur nom libre et n'ont pas de date de séance.

#### Scenario: Upload avec une date valide
- **WHEN** l'utilisateur envoie des photos avec la date de séance `2026-02-14`
- **THEN** l'album s'appelle `2026-02-14`
- **AND** sa date de séance est le 14 février 2026

#### Scenario: Format invalide
- **WHEN** l'utilisateur saisit `14/02/2026` comme date de séance
- **THEN** aucun album n'est créé
- **AND** le message indique le format attendu AAAA-MM-JJ
