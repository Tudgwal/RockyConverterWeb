# Spec Delta

## Purpose

Permettre au propriétaire d'un album converti de l'envoyer dans le dossier Google Drive commun de la troupe, fixé en configuration, avec son propre compte et son propre quota Drive.

## ADDED Requirements

### Requirement: Dossier commun configuré
Le système SHALL exporter les albums dans le dossier Drive dont l'ID vient de `GOOGLE_DRIVE_EXPORT_FOLDER_ID`. Le système MUST NOT écrire ailleurs dans le Drive de l'utilisateur.

#### Scenario: Variable absente
- **WHEN** `GOOGLE_DRIVE_EXPORT_FOLDER_ID` n'est pas configurée
- **THEN** le bouton « Exporter vers Drive » n'est pas affiché

### Requirement: Autorisation du dossier commun
Le système SHALL demander à chaque utilisateur, une fois, de sélectionner le dossier commun dans le Google Picker avant son premier export. Le système MUST refuser une sélection dont l'ID diffère de `GOOGLE_DRIVE_EXPORT_FOLDER_ID`.

#### Scenario: Première autorisation
- **WHEN** un utilisateur ayant lié son compte Google clique sur « Exporter vers Drive » pour la première fois
- **THEN** le Picker s'ouvre positionné sur le dossier commun
- **AND** après sélection, l'export est mis en file

#### Scenario: Mauvais dossier choisi
- **WHEN** l'utilisateur sélectionne un autre dossier dans le Picker
- **THEN** le système refuse la sélection
- **AND** affiche « Sélectionnez le dossier de la troupe »

#### Scenario: Accès au dossier perdu
- **WHEN** Drive refuse l'accès au dossier commun pendant un export
- **THEN** l'export passe en `error`
- **AND** le système redemande l'autorisation du dossier au prochain export

### Requirement: Export d'un album converti
Le système SHALL proposer « Exporter vers Drive » sur un album au statut `completed` dont le propriétaire a lié un compte Google. L'export MUST être exécuté par le worker `run_jobs`, pas par le processus web.

#### Scenario: Demande d'export
- **WHEN** le propriétaire d'un album converti, dossier déjà autorisé, clique sur « Exporter vers Drive »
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
