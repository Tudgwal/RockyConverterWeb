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
Le système SHALL proposer « Exporter vers Drive » sur un album au statut `completed`, doté d'une date de séance, dont le propriétaire a lié un compte Google et qui n'a pas déjà été exporté avec succès. L'export MUST être exécuté par le worker `run_jobs`, pas par le processus web.

#### Scenario: Demande d'export
- **WHEN** le propriétaire d'un album converti clique sur « Exporter vers Drive »
- **THEN** l'export passe en `queued`
- **AND** la page affiche sa progression jusqu'à `completed`

#### Scenario: Contenu exporté
- **WHEN** l'export d'un album de la séance du 2026-02-14 se termine
- **THEN** le dossier commun contient `2026/2026-02-14/`
- **AND** ce dossier contient toutes les images converties de l'album
- **AND** la page affiche un lien vers ce dossier à la place du bouton

#### Scenario: Album non converti ou sans date de séance
- **WHEN** un album n'est pas au statut `completed`, ou n'a pas de date de séance
- **THEN** le bouton « Exporter vers Drive » n'est pas affiché

### Requirement: Dossiers partagés entre membres
Le système SHALL enregistrer en base l'ID de chaque dossier d'année et de séance qu'il crée dans le Drive, et MUST réutiliser cet ID pour tout export suivant, quel que soit le membre. Le système MUST NOT chercher un dossier par son nom.

#### Scenario: Deuxième membre sur la même séance
- **WHEN** le membre A a exporté un album du 2026-02-14
- **AND** le membre B exporte ensuite un album du 2026-02-14
- **THEN** les images de B arrivent dans le même dossier `2026/2026-02-14/`
- **AND** aucun second dossier `2026` ou `2026-02-14` n'est créé

#### Scenario: Dossier supprimé à la main
- **WHEN** le dossier enregistré pour une séance a été supprimé dans Drive
- **THEN** l'export recrée ce dossier et enregistre son nouvel ID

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
