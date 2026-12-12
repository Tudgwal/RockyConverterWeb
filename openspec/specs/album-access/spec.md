# album-access Specification

## Purpose

Définir qui peut voir et agir sur un album, pour qu'un utilisateur approuvé n'accède qu'à ses propres albums, et retirer les points d'entrée de debug.

## Requirements

### Requirement: Propriétaire d'album
Le système SHALL enregistrer l'utilisateur qui crée un album comme son propriétaire.

#### Scenario: Création d'album
- **WHEN** un utilisateur approuvé crée un album
- **THEN** l'album a pour propriétaire cet utilisateur

### Requirement: Accès restreint au propriétaire
Le système SHALL limiter la liste, la conversion, la progression, le téléchargement et la suppression d'un album à son propriétaire. Pour tout autre utilisateur, le système MUST répondre comme si l'album n'existait pas (404).

#### Scenario: Liste des albums
- **WHEN** un utilisateur approuvé ouvre la page d'accueil
- **THEN** il ne voit que ses propres albums

#### Scenario: Suppression de l'album d'un autre
- **WHEN** un utilisateur envoie une demande de suppression avec l'id d'un album dont il n'est pas propriétaire
- **THEN** le système répond 404
- **AND** l'album n'est pas supprimé

### Requirement: Albums sans propriétaire
Le système SHALL rendre les albums sans propriétaire, créés avant cette fonctionnalité, accessibles aux seuls comptes staff.

#### Scenario: Album historique
- **WHEN** un compte staff ouvre la page d'accueil
- **THEN** il voit aussi les albums sans propriétaire

### Requirement: Pas de page de debug
Le système MUST NOT exposer de route affichant la configuration interne de l'application.

#### Scenario: Accès à l'ancienne route debug
- **WHEN** un utilisateur ouvre `/debug/`
- **THEN** le système répond 404

### Requirement: Suppression refusée pendant la conversion
Le système SHALL refuser la suppression d'un album au statut `converting` et afficher un message demandant d'attendre la fin de la conversion. Un album au statut `queued` MAY être supprimé : il quitte alors la file.

#### Scenario: Suppression d'un album en cours de conversion
- **WHEN** le propriétaire demande la suppression d'un album au statut `converting`
- **THEN** l'album et ses fichiers sont conservés
- **AND** un message indique d'attendre la fin de la conversion

#### Scenario: Suppression d'un album en file
- **WHEN** le propriétaire supprime un album au statut `queued`
- **THEN** l'album est supprimé et le worker ne le traite pas
