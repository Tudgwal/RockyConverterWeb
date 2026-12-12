# Proposal

## Why

Aujourd'hui, un album converti se récupère uniquement en ZIP par téléchargement. Les membres de la troupe veulent l'envoyer directement dans le dossier Google Drive commun de la troupe, chacun avec son propre espace de stockage, sans passer par leur disque local.

## What Changes

- Ajouter un bouton « Connecter mon compte Google » : flux OAuth 2.0 Google, compte lié à l'utilisateur Django.
- Stocker le refresh token chiffré en base, par utilisateur.
- Ajouter un bouton « Exporter vers Drive » sur les albums convertis.
- L'export crée un sous-dossier par album, contenant les images converties, dans le dossier commun de la troupe dont l'ID est fixé en configuration.
- Avant son premier export, chaque utilisateur sélectionne une fois le dossier commun dans le Google Picker, pour donner l'accès à l'application.
- L'export tourne dans le worker `run_jobs`, avec statut et progression, comme la conversion.
- Ajouter un bouton « Déconnecter Google » qui révoque le token et le supprime.

## Capabilities

### New Capabilities

- `google-account-link`: liaison et déliaison d'un compte Google à un utilisateur.
- `google-drive-export`: export d'un album converti vers le Drive de son propriétaire.

### Modified Capabilities

Aucune.

## Impact

- Dépend de `harden-album-handling` : worker `run_jobs` et propriétaire d'album.
- Nouvelles dépendances : `google-auth`, `google-auth-oauthlib`, `google-api-python-client`, `cryptography`.
- Nouveau modèle `GoogleAccount` ; nouveaux champs d'export sur `Album`.
- Nouvelles variables `.env` : `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET`, `GOOGLE_OAUTH_REDIRECT_URI`, `GOOGLE_DRIVE_EXPORT_FOLDER_ID`, `GOOGLE_PICKER_API_KEY`, `GOOGLE_CLOUD_PROJECT_NUMBER`, `GOOGLE_TOKEN_ENCRYPTION_KEY`.
- Prérequis hors code : projet Google Cloud (gratuit), écran de consentement OAuth, client OAuth « Application Web », clé API pour le Picker. À créer par le mainteneur.
- Point non vérifié : l'écriture dans un dossier choisi via le Picker avec `drive.file`. Un spike le tranche en premier ; plan B décrit dans `design.md`.
- La connexion Django (inscription + approbation admin) reste inchangée.
