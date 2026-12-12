# Tasks

## 1. Spike : écriture dans le dossier commun (bloquant)

- [x] 1.1 Dans un projet Google Cloud de test, avec un token `drive.file` d'un compte membre : appeler `files.create` avec `parents=[<id du dossier commun>]`, avant et après sélection dans le Picker. Vérif : fait le 2026-12-12. HTTP 200 dès avant le Picker ; `owners` = le membre, donc son quota.
- [x] 1.2 Retirer le Picker de `design.md`, `proposal.md` et des specs, garder les plans de secours. Vérif : plus aucune mention de `GOOGLE_PICKER_API_KEY` ni de `folder_authorized_at` hors plans de secours.

## 2. Prérequis Google (mainteneur, hors code)

- [x] 2.1 Créer un projet Google Cloud, activer l'API Google Drive. Vérif : fait pour le spike ; l'API Google Picker peut être désactivée.
- [ ] 2.2 Configurer l'écran de consentement : type External, scopes `openid`, `email`, `drive.file`. Vérif : aucun scope sensible ou restreint listé.
- [ ] 2.3 Créer un client OAuth « Application Web » avec les URI de redirection dev (`http://localhost:8000/google/callback/`) et prod. Vérif : client ID et secret dans le `.env` local, jamais commités.
- [ ] 2.4 Passer l'écran de consentement en « In production » (« Publish app ») avant la mise en service. Vérif : un token obtenu fonctionne encore après 7 jours.

## 3. Configuration

- [x] 3.1 Ajouter les dépendances Google et `cryptography` à `requirements.txt`, versions épinglées. Vérif : `pip install` OK dans WSL, 74 tests OK sans avertissement.
- [ ] 3.2 Ajouter les variables `GOOGLE_*` à `settings.py` et `.env.example`. Vérif : boutons Google masqués quand les variables manquent. (`settings.py` fait et testé ; `.env.example` reste à compléter.)

## 4. Liaison de compte

- [x] 4.1 Modèle `GoogleAccount` + migration, token chiffré par Fernet. Vérif : test qui lit la colonne brute et ne trouve pas le token en clair.
- [x] 4.2 Vues `google/connect/`, `google/callback/`, `google/disconnect/` (state + PKCE). Vérif : tests avec `Flow` simulé, dont state invalide → 400 et refus → message.
- [x] 4.3 Afficher l'état de liaison sur la page d'accueil. Vérif : test de template.
- [ ] 4.4 Liaison réelle en dev avec le client OAuth du projet Google Cloud. Vérif : compte lié, puis déconnecté, sur `http://localhost:8000`.

## 5. Export

- [ ] 5.1 Champs d'export sur `Album` + migration. Vérif : `migrate` OK sur une copie de la base.
- [ ] 5.2 Client Drive : sous-dossier d'album dans le dossier commun, upload résumable. Vérif : tests avec l'API Drive simulée.
- [ ] 5.3 Traitement des exports dans `run_jobs`, avec reprise au démarrage. Vérif : test d'une itération worker.
- [ ] 5.4 Gestion des erreurs : `invalid_grant`, quota plein, 403/404 sur le dossier commun. Vérif : tests dédiés.
- [ ] 5.5 Bouton, progression et lien vers le sous-dossier Drive dans `index.html`. Vérif : test manuel bout en bout avec deux vrais comptes Google en dev.

## 6. Documentation

- [ ] 6.1 Section README « Export Google Drive » : projet Google Cloud, variables, sauvegarde de la clé de chiffrement. Vérif : relecture.
