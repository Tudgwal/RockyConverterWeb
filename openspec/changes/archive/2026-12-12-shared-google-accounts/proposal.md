# Proposal

## Why

- Les membres n'exportent en pratique qu'avec 2 comptes Google, ceux de la troupe. Relier un compte par membre est inutile, et oblige à partager les mots de passe.
- Quand le Drive d'un compte est plein, l'export échoue alors que l'autre compte a de la place.

## What Changes

- Un administrateur relie les comptes Google de la troupe depuis l'admin Django, une fois par compte. Un compte est marqué prioritaire.
- Les membres ne relient plus de compte personnel. Le bouton « Connecter mon compte Google » disparaît. **BREAKING** : la migration supprime les comptes personnels déjà liés (révocation tentée).
- À l'export, le membre autorisé choisit le compte ; le compte prioritaire est présélectionné.
- Si le Drive du compte choisi est plein, l'export continue automatiquement avec l'autre compte.
- L'autorisation « Export Google Drive » par membre (admin) est conservée.

## Capabilities

### New Capabilities

Aucune.

### Modified Capabilities

- `google-account-link`: comptes de la troupe reliés par l'admin, compte prioritaire ; fin des comptes personnels.
- `google-drive-export`: choix du compte à l'export, bascule si Drive plein, quota du compte utilisé.

## Impact

- Code : `converter/models.py` (`GoogleAccount` sans utilisateur, `Album.export_account`), `converter/admin.py`, `converter/views/google_link.py`, `converter/drive_export.py`, templates de l'accueil.
- Migration 0018 : suppression des comptes personnels, nouveau schéma de `GoogleAccount`.
- Pas de nouvelle dépendance. L'URI de redirection OAuth ne change pas.
