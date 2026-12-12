# Tasks

## 1. Spike : écriture dans le dossier commun (bloquant)

- [x] 1.1 Dans un projet Google Cloud de test, avec un token `drive.file` d'un compte membre : appeler `files.create` avec `parents=[<id du dossier commun>]`, avant et après sélection dans le Picker. Vérif : fait le 2026-12-12. HTTP 200 dès avant le Picker ; `owners` = le membre, donc son quota.
- [x] 1.3 Spike 2 : un membre B retrouve-t-il un sous-dossier créé via l'app par A ? Vérif : fait le 2026-12-12. `files.list` vide pour B ; création de sous-dossier et de fichier par ID : HTTP 200. D'où le registre `DriveFolder`.
- [x] 1.2 Retirer le Picker de `design.md`, `proposal.md` et des specs, garder les plans de secours. Vérif : plus aucune mention de `GOOGLE_PICKER_API_KEY` ni de `folder_authorized_at` hors plans de secours.

## 2. Prérequis Google (mainteneur, hors code)

- [x] 2.1 Créer un projet Google Cloud, activer l'API Google Drive. Vérif : fait pour le spike ; l'API Google Picker peut être désactivée.
- [x] 2.2 Configurer l'écran de consentement : type External, scopes `openid`, `email`, `drive.file`. Vérif : app de prod créée par le mainteneur le 2026-12-12.
- [x] 2.3 Créer un client OAuth « Application Web » avec l'URI de redirection de prod (`https://rocky.tudgwal.fr/google/callback/`). Vérif : liaison et export réels en prod le 2026-12-12 ; client ID et secret jamais commités.
- [x] 2.4 Passer l'écran de consentement en « In production » (« Publish app ») avant la mise en service. Vérif : publiée par le mainteneur le 2026-12-12 ; les comptes liés pendant le mode Test doivent être reliés une fois.

## 3. Configuration

- [x] 3.1 Ajouter les dépendances Google et `cryptography` à `requirements.txt`, versions épinglées. Vérif : `pip install` OK dans WSL, 74 tests OK sans avertissement.
- [x] 3.2 Ajouter les variables `GOOGLE_*` à `settings.py` et `.env.example`. Vérif : boutons Google masqués quand les variables manquent (test `DisabledTests`).

## 4. Liaison de compte

- [x] 4.1 Modèle `GoogleAccount` + migration, token chiffré par Fernet. Vérif : test qui lit la colonne brute et ne trouve pas le token en clair.
- [x] 4.2 Vues `google/connect/`, `google/callback/`, `google/disconnect/` (state + PKCE). Vérif : tests avec `Flow` simulé, dont state invalide → 400 et refus → message.
- [x] 4.3 Afficher l'état de liaison sur la page d'accueil. Vérif : test de template.
- [x] 4.4 Liaison réelle en dev avec le client OAuth du projet Google Cloud. Vérif : compte lié sur `http://localhost:8000` le 2026-12-12.

## 5. Export

- [x] 5.0 Date de séance à l'upload (`session_date`, migration 0015), utilisée comme nom d'album. Vérif : tests `test_session_date`, format invalide refusé.
- [x] 5.1 Champs d'export sur `Album`, modèle `DriveFolder` + migration 0016. Vérif : `makemigrations --check` propre ; `migrate` sur une copie de la base de prod reste à faire au déploiement.
- [x] 5.2 Client Drive : dossiers `<année>/<date>` via le registre `DriveFolder` (séance recréée sur 404 ; année retirée du registre sur 404), upload résumable. Vérif : tests avec l'API Drive simulée, dont deux membres sur la même séance.
- [x] 5.2b Demande d'export avec année inconnue : choix « créer » ou « URL existante », extraction de l'ID depuis l'URL. Vérif : tests des formats d'URL acceptés et refusés, et de l'année déjà connue (pas de question).
- [x] 5.3 Traitement des exports dans `run_jobs`, avec reprise au démarrage. Vérif : test d'une itération worker.
- [x] 5.4 Gestion des erreurs : `invalid_grant`, quota plein, 403/404 sur le dossier commun. Vérif : tests dédiés.
- [x] 5.5 Bouton, question sur l'année (fenêtre), progression et lien vers le dossier Drive dans `index.html`, accueil responsive. Vérif : export réel en dev le 2026-12-12 (un compte) ; fenêtre et affichage mobile 375 px vérifiés. Cas « deux membres sur la même séance » couvert par les tests uniquement : jugé improbable par le mainteneur.
- [x] 5.6 Déploiement : dépendances, migrations 0014 à 0016, variables `GOOGLE_*` sur le serveur, URI de prod dans le client OAuth. Vérif : services redémarrés en prod le 2026-12-12.
- [x] 5.7 Retours du mainteneur : bouton d'export à la taille des autres, progression dans la colonne Statut ; arborescence de séance (`Toutes les photos`, `Exclues`, `Selection/Insta`, `Selection/Facebook`) ; autorisation « Export Google Drive » donnée dans l'admin (migration 0017, accordée aux comptes déjà liés). Vérif : 114 tests ; affichage bureau et mobile vérifié en dev.
- [x] 5.8 Déploiement de 5.7 et export réel en prod. Vérif : confirmé par le mainteneur le 2026-12-12.

## 6. Documentation

- [x] 6.1 Section README « Export Google Drive » : projet Google Cloud, variables, sauvegarde de la clé de chiffrement et de la base. Vérif : relecture.
