# album-storage Specification

## Purpose

Définir où et comment les albums sont stockés sur disque, pour qu'aucune entrée utilisateur ne puisse lire, écrire ou supprimer hors du dossier des albums.

## Requirements

### Requirement: Dossier d'album dérivé de l'identifiant
Le système SHALL stocker chaque nouvel album dans `MEDIA_ROOT/albums/<id>/`, où `<id>` est l'identifiant de l'album en base. Le nom saisi par l'utilisateur MUST NOT intervenir dans le chemin disque.

#### Scenario: Nom d'album contenant des caractères de chemin
- **WHEN** un utilisateur crée un album nommé `..`
- **THEN** les fichiers sont écrits dans `MEDIA_ROOT/albums/<id>/`
- **AND** l'album s'affiche sous le nom `..`

#### Scenario: Deux albums de même nom
- **WHEN** un utilisateur crée deux albums nommés `Spectacle`
- **THEN** chaque album a son propre dossier
- **AND** aucun fichier du premier album n'est écrasé

### Requirement: Confinement des opérations disque
Le système SHALL vérifier, avant toute écriture ou suppression, que le chemin résolu se trouve sous `MEDIA_ROOT/albums/`. Sinon, le système MUST refuser l'opération et journaliser une erreur.

#### Scenario: Chemin stocké hors du dossier des albums
- **WHEN** la suppression d'un album dont le chemin résolu est `MEDIA_ROOT` est demandée
- **THEN** aucun fichier n'est supprimé
- **AND** l'utilisateur voit un message d'erreur

### Requirement: Extraction d'archive confinée
Le système SHALL extraire les membres d'une archive ZIP ou TAR uniquement à l'intérieur du dossier de l'album. Le système MUST ignorer tout membre dont le chemin résolu sort de ce dossier, ainsi que les liens symboliques et les fichiers spéciaux.

#### Scenario: Archive TAR avec chemin remontant
- **WHEN** un utilisateur uploade un TAR contenant `../../etc/evil.jpg`
- **THEN** ce membre n'est pas écrit
- **AND** les autres images valides de l'archive sont importées

#### Scenario: Archive ZIP avec chemin absolu
- **WHEN** un utilisateur uploade un ZIP contenant `/tmp/evil.jpg`
- **THEN** aucun fichier n'est écrit hors du dossier de l'album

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

### Requirement: Date de séance
Le système SHALL demander à l'upload la date de la séance au format `YYYY-MM-DD`, à la place d'un nom libre, et MUST refuser tout autre format. L'album prend cette date comme nom. Les albums créés avant ce champ gardent leur nom libre et n'ont pas de date de séance.

#### Scenario: Upload avec une date valide
- **WHEN** l'utilisateur envoie des photos avec la date de séance `2026-02-14`
- **THEN** l'album s'appelle `2026-02-14`
- **AND** sa date de séance est le 14 février 2026

#### Scenario: Format invalide
- **WHEN** l'utilisateur saisit `14/02/2026` comme date de séance
- **THEN** aucun album n'est créé
- **AND** le message indique le format attendu AAAA-MM-JJ
