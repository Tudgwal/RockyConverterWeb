# Spec Delta

## Purpose

Garder le worker de conversion en marche quand un album disparaît de la base pendant son traitement.

## ADDED Requirements

### Requirement: Album supprimé pendant le traitement
Le système SHALL arrêter la conversion d'un album supprimé en cours de traitement, supprimer ses fichiers temporaires, puis traiter l'album suivant. Le worker MUST NOT s'arrêter sur cette erreur.

#### Scenario: Album supprimé par l'admin pendant sa conversion
- **WHEN** un album est supprimé de la base pendant que le worker le convertit
- **THEN** le worker abandonne cet album sans erreur fatale
- **AND** le dossier temporaire `<id>_resized` n'existe plus
- **AND** l'album suivant de la file est converti
