# Tasks

## 1. Suppression et worker

- [x] 1.1 Le worker met à jour la progression par `QuerySet.update()` et arrête la conversion si l'album n'existe plus. Vérif : test qui supprime l'album pendant la conversion puis convertit l'album suivant.
- [x] 1.2 La vue `delete` refuse un album au statut `converting`. Vérif : tests `converting` refusé, `queued` accepté.

## 2. Upload

- [x] 2.1 La vue `upload` répond en JSON aux requêtes XHR (succès + URL de redirection, ou erreurs en 400). Vérif : tests succès et échec.
- [x] 2.2 `upload.html` affiche les erreurs renvoyées et ne redirige qu'en cas de succès. Vérif : test dans le navigateur en dev (archive vide → erreur sur la page ; une photo → accueil avec « créé avec succès »).

## 3. Déploiement

- [x] 3.1 Déployer (`git pull`, redémarrer `rockyconverter` et `rockyconverter-worker`), puis archiver ce change. Vérif : déployé le 2026-12-12 ; message d'erreur d'upload confirmé en prod.
