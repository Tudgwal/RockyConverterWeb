# google-drive-export Specification

## Purpose

Permettre au propriétaire d'un album converti de l'envoyer dans le dossier Google Drive commun de la troupe, fixé en configuration, avec son propre compte et son propre quota Drive.

## Requirements

### Requirement: Dossier commun configuré
Le système SHALL exporter les albums dans le dossier Drive dont l'ID vient de `GOOGLE_DRIVE_EXPORT_FOLDER_ID`. Le système MUST NOT écrire ailleurs dans le Drive de l'utilisateur.

#### Scenario: Variable absente
- **WHEN** `GOOGLE_DRIVE_EXPORT_FOLDER_ID` n'est pas configurée
- **THEN** le bouton « Exporter vers Drive » n'est pas affiché

### Requirement: Accès au dossier commun
Le système SHALL écrire dans le dossier commun avec le seul compte Google lié de l'utilisateur, sans étape de sélection du dossier. Quand Drive refuse l'accès au dossier, le système MUST passer l'export en `error` avec un message explicite.

#### Scenario: Premier export sans sélection du dossier commun
- **WHEN** un utilisateur ayant lié son compte Google clique sur « Exporter vers Drive » pour la première fois, l'année de la séance étant connue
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
- **AND** le sous-dossier `Toutes les photos` contient toutes les images converties de l'album
- **AND** la page affiche un lien vers le dossier `2026-02-14` à la place du bouton

#### Scenario: Progression affichée dans le statut
- **WHEN** un export est en file ou en cours
- **THEN** la colonne Statut affiche l'état de l'export et une barre de progression
- **AND** la colonne Actions ne contient que des boutons de taille homogène

#### Scenario: Album non converti ou sans date de séance
- **WHEN** un album n'est pas au statut `completed`, ou n'a pas de date de séance
- **THEN** le bouton « Exporter vers Drive » n'est pas affiché

### Requirement: Arborescence d'une séance
Le système SHALL créer dans chaque dossier de séance les sous-dossiers `Toutes les photos`, `Exclues` et `Selection`, et dans `Selection` les sous-dossiers `Insta` et `Facebook`. Les images exportées MUST aller dans `Toutes les photos`. Le système SHALL enregistrer l'ID de chaque sous-dossier comme celui des dossiers d'année et de séance.

#### Scenario: Premier export d'une séance
- **WHEN** le premier export de la séance du 2026-02-14 se termine
- **THEN** `2026-02-14/` contient `Toutes les photos/`, `Exclues/` et `Selection/`
- **AND** `Selection/` contient `Insta/` et `Facebook/`
- **AND** les images sont dans `Toutes les photos/`

#### Scenario: Dossier de séance créé avant l'arborescence
- **WHEN** un dossier de séance enregistré n'a pas encore ses sous-dossiers
- **THEN** l'export suivant les crée dans ce dossier, sans recréer le dossier de séance

#### Scenario: Sous-dossier « Toutes les photos » supprimé à la main
- **WHEN** le dossier `Toutes les photos` enregistré a été supprimé dans Drive
- **THEN** l'export le recrée dans le même dossier de séance

### Requirement: Dossiers partagés entre membres
Le système SHALL enregistrer en base l'ID de chaque dossier d'année et de séance qu'il crée dans le Drive, et MUST réutiliser cet ID pour tout export suivant, quel que soit le membre. Le système MUST NOT chercher un dossier par son nom.

#### Scenario: Deuxième membre sur la même séance
- **WHEN** le membre A a exporté un album du 2026-02-14
- **AND** le membre B exporte ensuite un album du 2026-02-14
- **THEN** les images de B arrivent dans le même dossier `2026/2026-02-14/`
- **AND** aucun second dossier `2026` ou `2026-02-14` n'est créé

#### Scenario: Dossier de séance supprimé à la main
- **WHEN** le dossier enregistré pour une séance a été supprimé dans Drive
- **THEN** l'export recrée ce dossier et enregistre son nouvel ID

### Requirement: Dossier d'année choisi par l'utilisateur
Quand l'année d'une séance n'est pas encore enregistrée, le système SHALL demander à l'utilisateur dans une fenêtre, avant de mettre l'export en file, soit de créer le dossier d'année, soit de coller l'URL d'un dossier d'année existant. Le système MUST extraire l'ID d'une URL de dossier `drive.google.com` et MUST refuser toute autre URL.

#### Scenario: Année inconnue, dossier à créer
- **WHEN** un utilisateur exporte le premier album de 2026 et choisit « Non : le créer dans le dossier commun »
- **THEN** l'export crée `2026` dans le dossier commun
- **AND** l'ID de `2026` est enregistré pour toute la troupe

#### Scenario: Année inconnue, dossier existant
- **WHEN** l'utilisateur choisit « Oui : je colle son URL » et colle `https://drive.google.com/drive/folders/1AbC`
- **THEN** l'ID `1AbC` est enregistré comme dossier de 2026
- **AND** l'export écrit dans ce dossier

#### Scenario: URL invalide
- **WHEN** l'utilisateur colle une URL qui n'est pas un lien de dossier Drive
- **THEN** l'export n'est pas mis en file
- **AND** un message demande l'URL d'un dossier Google Drive

#### Scenario: Année déjà connue
- **WHEN** l'année 2026 est enregistrée
- **THEN** l'export est mis en file sans question

#### Scenario: Dossier d'année introuvable
- **WHEN** Drive répond 404 sur l'ID enregistré pour 2026
- **THEN** l'export passe en `error`
- **AND** l'année 2026 est retirée du registre, et la question sera reposée au prochain export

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
