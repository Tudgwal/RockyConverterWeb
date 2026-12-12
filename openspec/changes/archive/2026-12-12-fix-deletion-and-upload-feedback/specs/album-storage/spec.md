# Spec Delta

## Purpose

Montrer à l'utilisateur le vrai résultat de son upload, succès ou erreur, au lieu d'un succès annoncé d'office.

## ADDED Requirements

### Requirement: Résultat réel de l'upload
Le système SHALL indiquer à l'utilisateur le résultat réel d'un upload : en cas de succès, redirection vers l'accueil avec le message de création ; en cas d'échec, message d'erreur sur la page d'upload. La page MUST NOT annoncer un succès quand l'album n'a pas été créé.

#### Scenario: Upload réussi
- **WHEN** l'utilisateur envoie des photos valides depuis la page d'upload
- **THEN** il arrive sur l'accueil
- **AND** le message « Album "…" créé avec succès » s'affiche

#### Scenario: Upload refusé
- **WHEN** l'utilisateur envoie une archive sans image valide
- **THEN** il reste sur la page d'upload
- **AND** le message « Aucun fichier valide n'a été uploadé. » s'affiche
- **AND** aucun message de succès n'apparaît
