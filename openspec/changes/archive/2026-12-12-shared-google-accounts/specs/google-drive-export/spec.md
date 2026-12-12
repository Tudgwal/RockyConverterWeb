# Spec Delta

## Purpose

Exporter avec l'un des comptes Google de la troupe, choisi par le membre, et continuer sur l'autre compte quand le Drive du premier est plein.

## ADDED Requirements

### Requirement: Choix du compte d'export
Le système SHALL faire choisir au membre, à l'export, le compte de la troupe à utiliser quand plusieurs comptes sont reliés. Le compte prioritaire MUST être présélectionné. Avec un seul compte, le système SHALL l'utiliser sans question.

#### Scenario: Deux comptes reliés
- **WHEN** un membre autorisé clique sur « Exporter vers Drive »
- **THEN** une fenêtre propose les deux comptes, le prioritaire étant coché
- **AND** l'export utilise le compte choisi

#### Scenario: Compte inconnu
- **WHEN** la demande d'export désigne un compte qui n'existe pas
- **THEN** l'export n'est pas mis en file

### Requirement: Bascule quand le Drive est plein
Quand Drive refuse un fichier faute d'espace sur le compte utilisé, le système SHALL reprendre ce fichier et la suite de l'export avec un autre compte de la troupe, le prioritaire d'abord. Sans autre compte disponible, le système MUST passer l'export en `error` avec le message d'espace insuffisant.

#### Scenario: Compte choisi plein
- **WHEN** le Drive du compte A est plein pendant un export
- **AND** le compte B est relié
- **THEN** les fichiers restants sont envoyés avec B dans les mêmes dossiers
- **AND** l'export se termine en `completed`
- **AND** la page indique que l'album a été exporté avec B

#### Scenario: Tous les comptes pleins
- **WHEN** les Drive de A et de B sont pleins
- **THEN** l'export passe en `error`
- **AND** le message indique que l'espace Drive est insuffisant

## MODIFIED Requirements

### Requirement: Dossier commun configuré
Le système SHALL exporter les albums dans le dossier Drive dont l'ID vient de `GOOGLE_DRIVE_EXPORT_FOLDER_ID`. Le système MUST NOT écrire ailleurs dans le Drive des comptes de la troupe.

#### Scenario: Variable absente
- **WHEN** `GOOGLE_DRIVE_EXPORT_FOLDER_ID` n'est pas configurée
- **THEN** le bouton « Exporter vers Drive » n'est pas affiché

### Requirement: Accès au dossier commun
Le système SHALL écrire dans le dossier commun avec le compte de la troupe utilisé pour l'export, sans étape de sélection du dossier. Quand Drive refuse l'accès au dossier, le système MUST passer l'export en `error` avec un message explicite.

#### Scenario: Premier export sans sélection du dossier commun
- **WHEN** un membre autorisé clique sur « Exporter vers Drive » pour la première fois, l'année de la séance étant connue et un seul compte de la troupe étant relié
- **THEN** l'export est mis en file sans autre étape

#### Scenario: Accès au dossier perdu
- **WHEN** Drive répond 403 ou 404 sur le dossier commun pendant un export
- **THEN** l'export passe en `error`
- **AND** la page affiche « Ce compte Google n'a pas accès au dossier de la troupe »

### Requirement: Export d'un album converti
Le système SHALL proposer « Exporter vers Drive » sur un album au statut `completed`, doté d'une date de séance, dont le propriétaire est autorisé à exporter, quand au moins un compte de la troupe est relié et que l'album n'a pas déjà été exporté avec succès. L'export MUST être exécuté par le worker `run_jobs`, pas par le processus web.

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

#### Scenario: Aucun compte de la troupe relié
- **WHEN** aucun compte Google de la troupe n'est relié
- **THEN** le bouton « Exporter vers Drive » n'est pas affiché

### Requirement: Token expiré ou révoqué
Le système SHALL passer l'export en `error` quand Google refuse le refresh token du compte utilisé, avec un message qui demande à un administrateur de relier à nouveau ce compte. Le système MUST NOT supprimer le compte.

#### Scenario: Accès révoqué depuis le compte Google
- **WHEN** l'accès de l'application a été retiré dans le compte Google A
- **AND** un membre lance un export avec A
- **THEN** l'export passe en `error`
- **AND** la page indique qu'un administrateur doit relier à nouveau A

## REMOVED Requirements

### Requirement: Stockage de l'utilisateur
**Reason**: les fichiers sont créés avec un compte de la troupe, plus avec celui du membre ; remplacé par « Choix du compte d'export » et « Bascule quand le Drive est plein ».
**Migration**: aucune.
