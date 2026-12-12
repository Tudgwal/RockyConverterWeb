# Proposal

## Why

- Un album supprimé pendant sa conversion fait échouer le worker : la mise à jour de progression lève « Save with update_fields did not affect any rows ». Erreur vue en prod le 19 février (ancien code), toujours possible avec le worker actuel.
- Supprimer un album en cours de conversion efface les fichiers que le worker est en train de lire.
- La page d'upload annonce « ✅ Album créé avec succès! » pour toute réponse 200, y compris quand le serveur a refusé l'upload. Le vrai message (succès ou erreur) est perdu.

## What Changes

- Le worker détecte un album supprimé, arrête sa conversion, nettoie les fichiers temporaires et passe au suivant.
- La suppression d'un album en cours de conversion est refusée avec un message.
- La vue d'upload répond en JSON aux requêtes XHR ; la page affiche le vrai résultat : erreurs sur place, ou redirection vers l'accueil avec le message de succès.

## Capabilities

### New Capabilities

Aucune.

### Modified Capabilities

- `album-conversion`: tolérance à la suppression d'un album en cours de traitement.
- `album-access`: suppression refusée pendant la conversion.
- `album-storage`: retour fiable de l'upload.

## Impact

- Code : `converter/jobs.py`, `converter/views/converter.py`, `converter/templates/converter/upload.html`.
- Pas de migration.
