# Spec Delta

## Purpose

Relier une fois pour toutes les comptes Google de la troupe, depuis l'admin, pour que les membres autorisés exportent avec eux sans jamais se connecter à Google.

## ADDED Requirements

### Requirement: Comptes Google de la troupe
Le système SHALL permettre à un membre du staff de relier un compte Google de la troupe via le flux OAuth 2.0 de Google, avec les seuls scopes `openid`, `email` et `drive.file`, depuis l'admin Django. Relier une adresse déjà reliée MUST remplacer son token. Les utilisateurs non staff MUST NOT pouvoir relier un compte.

#### Scenario: Liaison par un administrateur
- **WHEN** un membre du staff clique sur « Relier un compte Google » dans l'admin et accepte l'écran de consentement
- **THEN** le compte apparaît dans la liste des comptes Google de la troupe

#### Scenario: Utilisateur non staff
- **WHEN** un utilisateur non staff ouvre l'URL de liaison
- **THEN** il est renvoyé vers la connexion de l'admin et aucun compte n'est relié

#### Scenario: Paramètre state invalide
- **WHEN** le callback OAuth reçoit un `state` qui ne correspond pas à la session
- **THEN** le système refuse la liaison avec une erreur 400

### Requirement: Compte prioritaire
Le système SHALL marquer au plus un compte de la troupe comme prioritaire. Le premier compte relié MUST devenir prioritaire. L'admin SHALL permettre de changer le compte prioritaire.

#### Scenario: Changement de compte prioritaire
- **WHEN** l'administrateur rend le compte B prioritaire
- **THEN** B est prioritaire et A ne l'est plus

### Requirement: Retrait d'un compte de la troupe
Le système SHALL permettre de supprimer un compte de la troupe dans l'admin. Le système MUST alors tenter de révoquer le token auprès de Google, et MUST supprimer le compte même si la révocation échoue.

#### Scenario: Suppression dans l'admin
- **WHEN** l'administrateur supprime un compte de la troupe
- **THEN** le token est révoqué et supprimé
- **AND** ce compte n'est plus proposé à l'export

## MODIFIED Requirements

### Requirement: Autorisation par un administrateur
Le système SHALL réserver l'export Drive aux utilisateurs dont le profil porte l'autorisation « Export Google Drive », donnée par un administrateur dans l'admin Django. L'autorisation MUST être distincte de l'approbation du compte.

#### Scenario: Utilisateur approuvé sans autorisation Google
- **WHEN** un utilisateur approuvé sans autorisation Google ouvre l'accueil
- **THEN** le bouton « Exporter vers Drive » n'est pas affiché
- **AND** un texte indique de demander l'accès à un administrateur
- **AND** l'URL d'export renvoie une erreur 403

#### Scenario: Autorisation retirée
- **WHEN** un administrateur retire l'autorisation d'un utilisateur
- **THEN** le bouton « Exporter vers Drive » disparaît
- **AND** un export déjà en file de cet utilisateur passe en erreur

## REMOVED Requirements

### Requirement: Liaison par OAuth 2.0
**Reason**: les membres ne relient plus de compte personnel ; remplacé par « Comptes Google de la troupe ».
**Migration**: la migration 0018 supprime les comptes personnels, après une tentative de révocation.

### Requirement: Déliaison
**Reason**: plus de compte personnel à délier ; remplacé par « Retrait d'un compte de la troupe ».
**Migration**: aucune action des membres.
