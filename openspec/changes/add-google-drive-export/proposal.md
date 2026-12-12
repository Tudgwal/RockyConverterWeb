# Proposal

## Why

Aujourd'hui, un album converti se récupère uniquement en ZIP par téléchargement. Les membres de la troupe veulent l'envoyer directement dans le dossier Google Drive commun de la troupe, chacun avec son propre espace de stockage, sans passer par leur disque local.

## What Changes

- Ajouter un bouton « Connecter mon compte Google » : flux OAuth 2.0 Google, compte lié à l'utilisateur Django.
- Stocker le refresh token chiffré en base, par utilisateur.
- Ajouter un bouton « Exporter vers Drive » sur les albums convertis.
- Remplacer le nom libre de l'album par la date de la séance (`YYYY-MM-DD`).
- L'export range les images dans `<dossier commun>/<année>/<date de séance>/`. L'ID du dossier commun est fixé en configuration ; les ID des dossiers créés sont gardés en base et partagés entre membres.
- L'export tourne dans le worker `run_jobs`, avec statut et progression, comme la conversion.
- Ajouter un bouton « Déconnecter Google » qui révoque le token et le supprime.

## Capabilities

### New Capabilities

- `google-account-link`: liaison et déliaison d'un compte Google à un utilisateur.
- `google-drive-export`: export d'un album converti vers le Drive de son propriétaire.

### Modified Capabilities

- `album-storage`: date de séance à la place du nom libre.

## Impact

- Dépend de `harden-album-handling` : worker `run_jobs` et propriétaire d'album.
- Nouvelles dépendances : `google-auth`, `google-auth-oauthlib`, `google-api-python-client`, `cryptography`.
- Nouveaux modèles `GoogleAccount` et `DriveFolder` ; nouveaux champs `session_date` et d'export sur `Album`.
- Nouvelles variables `.env` : `GOOGLE_OAUTH_CLIENT_ID`, `GOOGLE_OAUTH_CLIENT_SECRET`, `GOOGLE_OAUTH_REDIRECT_URI`, `GOOGLE_DRIVE_EXPORT_FOLDER_ID`, `GOOGLE_TOKEN_ENCRYPTION_KEY`.
- Prérequis hors code : projet Google Cloud (gratuit), API Drive, écran de consentement OAuth, client OAuth « Application Web ». À créer par le mainteneur.
- Le spike du 2026-12-12 a montré qu'avec `drive.file` un membre écrit dans le dossier commun par son seul ID : pas de Google Picker (voir `design.md`).
- La connexion Django (inscription + approbation admin) reste inchangée.
