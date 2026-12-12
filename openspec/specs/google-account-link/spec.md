# google-account-link Specification

## Purpose

Permettre à un utilisateur approuvé de lier son compte Google à son compte de l'application, pour que les exports Drive utilisent son propre espace de stockage.

## Requirements

### Requirement: Liaison par OAuth 2.0
Le système SHALL permettre à un utilisateur approuvé et autorisé de lier un compte Google via le flux OAuth 2.0 de Google, avec les seuls scopes `openid`, `email` et `drive.file`.

#### Scenario: Première liaison
- **WHEN** un utilisateur approuvé clique sur « Connecter mon compte Google » et accepte l'écran de consentement
- **THEN** son compte Google est lié à son utilisateur
- **AND** l'adresse Google liée s'affiche sur la page d'accueil

#### Scenario: Consentement refusé
- **WHEN** l'utilisateur refuse l'écran de consentement Google
- **THEN** aucun compte n'est lié
- **AND** un message indique que la liaison a été annulée

#### Scenario: Paramètre state invalide
- **WHEN** le callback OAuth reçoit un `state` qui ne correspond pas à la session
- **THEN** le système refuse la liaison avec une erreur 400

### Requirement: Autorisation par un administrateur
Le système SHALL réserver la liaison Google et l'export Drive aux utilisateurs dont le profil porte l'autorisation « Export Google Drive », donnée par un administrateur dans l'admin Django. L'autorisation MUST être distincte de l'approbation du compte.

#### Scenario: Utilisateur approuvé sans autorisation Google
- **WHEN** un utilisateur approuvé sans autorisation Google ouvre l'accueil
- **THEN** le bouton « Connecter mon compte Google » n'est pas affiché
- **AND** un texte indique de demander l'accès à un administrateur
- **AND** les URL de liaison et d'export renvoient une erreur 403

#### Scenario: Autorisation retirée
- **WHEN** un administrateur retire l'autorisation d'un utilisateur dont le compte Google est lié
- **THEN** le bouton « Exporter vers Drive » disparaît
- **AND** un export déjà en file de cet utilisateur passe en erreur
- **AND** l'utilisateur peut encore délier son compte Google

#### Scenario: Comptes déjà liés lors de la mise en place
- **WHEN** la migration qui ajoute l'autorisation s'applique
- **THEN** les utilisateurs qui ont déjà un compte Google lié reçoivent l'autorisation

### Requirement: Token chiffré au repos
Le système MUST stocker le refresh token Google chiffré en base, et MUST NOT l'écrire en clair dans la base ou les journaux.

#### Scenario: Lecture directe de la base
- **WHEN** on lit la table des comptes Google liés
- **THEN** le refresh token n'apparaît pas en clair

### Requirement: Déliaison
Le système SHALL permettre à l'utilisateur de délier son compte Google. Le système MUST alors révoquer le token auprès de Google et le supprimer de la base.

#### Scenario: Déconnexion Google
- **WHEN** l'utilisateur clique sur « Déconnecter Google »
- **THEN** le token est révoqué et supprimé
- **AND** le bouton « Exporter vers Drive » disparaît
