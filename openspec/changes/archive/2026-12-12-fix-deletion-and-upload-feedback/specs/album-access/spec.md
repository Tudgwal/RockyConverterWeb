# Spec Delta

## Purpose

Empêcher qu'une suppression efface les fichiers d'un album pendant que le worker les convertit.

## ADDED Requirements

### Requirement: Suppression refusée pendant la conversion
Le système SHALL refuser la suppression d'un album au statut `converting` et afficher un message demandant d'attendre la fin de la conversion. Un album au statut `queued` MAY être supprimé : il quitte alors la file.

#### Scenario: Suppression d'un album en cours de conversion
- **WHEN** le propriétaire demande la suppression d'un album au statut `converting`
- **THEN** l'album et ses fichiers sont conservés
- **AND** un message indique d'attendre la fin de la conversion

#### Scenario: Suppression d'un album en file
- **WHEN** le propriétaire supprime un album au statut `queued`
- **THEN** l'album est supprimé et le worker ne le traite pas
