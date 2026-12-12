# album-conversion Specification

## Purpose

Exécuter les conversions d'albums hors des workers web, pour qu'elles survivent au recyclage de Gunicorn et qu'aucun album ne reste bloqué en cours de conversion.

## Requirements

### Requirement: Conversion mise en file
Le système SHALL placer un album en statut `queued` quand l'utilisateur demande sa conversion, et répondre sans attendre la fin de la conversion. Le processus web MUST NOT exécuter la conversion lui-même.

#### Scenario: Demande de conversion
- **WHEN** le propriétaire clique sur « Convertir »
- **THEN** l'album passe en statut `queued`
- **AND** la réponse HTTP arrive en moins de 2 secondes

### Requirement: Worker de tâches dédié
Le système SHALL fournir une commande `manage.py run_jobs` qui traite les albums `queued` un par un, du plus ancien au plus récent. Le worker MUST passer l'album en `converting` avant de commencer, puis en `completed` ou `error` à la fin.

#### Scenario: Conversion réussie
- **WHEN** le worker traite un album `queued` contenant des images valides
- **THEN** l'album passe en `converting`, puis en `completed`
- **AND** `conversion_progress` vaut 100

#### Scenario: Recyclage d'un worker web pendant la conversion
- **WHEN** Gunicorn recycle un worker web pendant qu'un album est en `converting`
- **THEN** la conversion continue jusqu'à son terme

### Requirement: Reprise des conversions interrompues
Le système SHALL, au démarrage de `run_jobs`, passer en `error` tout album resté en `converting`, avec un message indiquant que la conversion a été interrompue.

#### Scenario: Worker tué pendant une conversion
- **WHEN** le worker est arrêté pendant qu'un album est en `converting`
- **AND** le worker redémarre
- **THEN** l'album passe en `error`
- **AND** son propriétaire peut relancer la conversion

### Requirement: Album supprimé pendant le traitement
Le système SHALL arrêter la conversion d'un album supprimé en cours de traitement, supprimer ses fichiers temporaires, puis traiter l'album suivant. Le worker MUST NOT s'arrêter sur cette erreur.

#### Scenario: Album supprimé par l'admin pendant sa conversion
- **WHEN** un album est supprimé de la base pendant que le worker le convertit
- **THEN** le worker abandonne cet album sans erreur fatale
- **AND** le dossier temporaire `<id>_resized` n'existe plus
- **AND** l'album suivant de la file est converti
