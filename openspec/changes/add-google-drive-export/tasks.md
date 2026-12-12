# Tasks

## 1. Spike : écriture via le Picker (bloquant)

- [ ] 1.1 Dans un projet Google Cloud de test, avec un token `drive.file` : sélectionner via le Picker un dossier partagé par un autre compte, puis appeler `files.create` avec `parents=[<id du dossier>]`. Vérif : le fichier est créé et compte dans le quota du compte qui l'envoie.
- [ ] 1.2 Si 1.1 échoue : basculer sur le plan B de `design.md` (scope `drive` non vérifié) et mettre à jour les specs. Vérif : `design.md` et specs à jour avant le groupe 4.

## 2. Prérequis Google (mainteneur, hors code)

- [ ] 2.1 Créer un projet Google Cloud, activer l'API Google Drive et l'API Google Picker. Vérif : les deux API sont listées comme activées.
- [ ] 2.2 Configurer l'écran de consentement : type External, scopes `openid`, `email`, `drive.file`. Vérif : aucun scope sensible ou restreint listé.
- [ ] 2.3 Créer un client OAuth « Application Web » avec les URI de redirection dev (`http://localhost:8000/google/callback/`) et prod. Vérif : client ID et secret dans le `.env` local, jamais commités.
- [ ] 2.4 Créer une clé API restreinte à l'API Picker et aux domaines de l'app. Vérif : la clé est refusée depuis un autre domaine.
- [ ] 2.5 Passer l'écran de consentement en « In production » (« Publish app ») avant la mise en service. Vérif : un token obtenu fonctionne encore après 7 jours.

## 3. Configuration

- [ ] 3.1 Ajouter les dépendances Google et `cryptography` à `requirements.txt`, versions épinglées. Vérif : `pip install -r requirements.txt` OK dans WSL.
- [ ] 3.2 Ajouter les variables `GOOGLE_*` à `settings.py` et `.env.example`. Vérif : boutons Google masqués quand les variables manquent.

## 4. Liaison de compte

- [ ] 4.1 Modèle `GoogleAccount` + migration, token chiffré par Fernet. Vérif : test qui lit la colonne brute et ne trouve pas le token en clair.
- [ ] 4.2 Vues `google/connect/`, `google/callback/`, `google/disconnect/` (state + PKCE). Vérif : tests avec `Flow` simulé, dont state invalide → 400 et refus → message.
- [ ] 4.3 Afficher l'état de liaison sur la page d'accueil. Vérif : test de template.

## 5. Autorisation du dossier commun

- [ ] 5.1 Page Picker positionnée sur `GOOGLE_DRIVE_EXPORT_FOLDER_ID`, access token court transmis à la page. Vérif : test manuel en dev.
- [ ] 5.2 Endpoint qui vérifie l'ID choisi et enregistre `folder_authorized_at`. Vérif : tests bon ID / mauvais ID.

## 6. Export

- [ ] 6.1 Champs d'export sur `Album` + migration. Vérif : `migrate` OK sur une copie de la base.
- [ ] 6.2 Client Drive : sous-dossier d'album dans le dossier commun, upload résumable. Vérif : tests avec l'API Drive simulée.
- [ ] 6.3 Traitement des exports dans `run_jobs`, avec reprise au démarrage. Vérif : test d'une itération worker.
- [ ] 6.4 Gestion des erreurs : `invalid_grant`, quota plein, 403/404 sur le dossier commun. Vérif : tests dédiés.
- [ ] 6.5 Bouton, progression et lien vers le sous-dossier Drive dans `index.html`. Vérif : test manuel bout en bout avec deux vrais comptes Google en dev.

## 7. Documentation

- [ ] 7.1 Section README « Export Google Drive » : projet Google Cloud, clé Picker, variables, sauvegarde de la clé de chiffrement. Vérif : relecture.
