# Spec Delta

## Purpose

Permettre au propriétaire d'un album converti de l'envoyer dans le dossier Google Drive commun de la troupe, fixé en configuration, avec son propre compte et son propre quota Drive.

## ADDED Requirements

### Requirement: Dossier commun configuré
Le système SHALL exporter les albums dans le dossier Drive dont l'ID vient de `GOOGLE_DRIVE_EXPORT_FOLDER_ID`. Le système MUST NOT écrire ailleurs dans le Drive de l'utilisateur.

#### Scenario: Variable absente
- **WHEN** `GOOGLE_DRIVE_EXPORT_FOLDER_ID` n'est pas configurée
- **THEN** le bouton « Exporter vers Drive » n'est pas affiché

### Requirement: Accès au dossier commun
Le système SHALL écrire dans le dossier commun avec le seul compte Google lié de l'utilisateur, sans étape de sélection du dossier. Quand Drive refuse l'accès au dossier, le système MUST passer l'export en `error` avec un message explicite.

#### Scenario: Premier export sans sélection
- **WHEN** un utilisateur ayant lié son compte Google clique sur « Exporter vers Drive » pour la première fois
- **THEN** l'export est mis en file sans autre étape

#### Scenario: Accès au dossier perdu
- **WHEN** Drive répond 403 ou 404 sur le dossier commun pendant un export
- **THEN** l'export passe en `error`
- **AND** la page affiche « Vous n'avez plus accès au dossier de la troupe »

### Requirement: Export d'un album converti
Le système SHALL proposer « Exporter vers Drive » sur un album au statut `completed` dont le propriétaire a lié un compte Google. L'export MUST être exécuté par le worker `run_jobs`, pas par le processus web.

#### Scenario: Demande d'export
- **WHEN** le propriétaire d'un album converti clique sur « Exporter vers Drive »
- **THEN** l'export passe en `queued`
- **AND** la page affiche sa progression jusqu'à `completed`

#### Scenario: Contenu exporté
- **WHEN** l'export d'un album se termine
- **THEN** le dossier commun contient un sous-dossier `<nom de l'album> (<date de conversion>)`
- **AND** ce sous-dossier contient toutes les images converties

#### Scenario: Album non converti
- **WHEN** un album n'est pas au statut `completed`
- **THEN** le bouton « Exporter vers Drive » n'est pas affiché

### Requirement: Stockage de l'utilisateur
Le système SHALL créer les fichiers exportés avec le compte Google de l'utilisateur qui exporte, pour qu'ils comptent dans son quota Drive.

#### Scenario: Quota Drive plein
- **WHEN** le Drive de l'utilisateur n'a plus d'espace
- **THEN** l'export passe en `error`
- **AND** le message indique que l'espace Drive est insuffisant

### Requirement: Token expiré ou révoqué
Le système SHALL passer l'export en `error` et demander à l'utilisateur de relier son compte Google quand Google refuse le refresh token.

#### Scenario: Accès révoqué depuis le compte Google
- **WHEN** l'utilisateur a retiré l'accès de l'application dans son compte Google
- **AND** il lance un export
- **THEN** l'export passe en `error`
- **AND** la page affiche « Reconnectez votre compte Google »
