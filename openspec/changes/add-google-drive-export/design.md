# Design

## Context

La troupe a un dossier Google Drive commun : un dossier du « Mon Drive » d'un membre, partagé en écriture avec les autres. Chaque membre exporte ses albums dans ce dossier, avec son propre compte Google et son propre quota. L'application agit donc au nom de chaque utilisateur via OAuth 2.0, et non via un compte de service.

Faits vérifiés dans la documentation Google (2026-12-12) :

- Les fichiers qu'un utilisateur ajoute dans un dossier partagé avec lui utilisent son propre stockage : « if you … add your own files into a folder someone shares with you, those new files use your storage ». Source : support.google.com/googleone/answer/9312312.
- Le scope `drive.file` est **non sensible**. Il donne accès aux fichiers créés par l'application et à ceux que l'utilisateur ouvre avec elle ou lui partage via le Google Picker. Source : developers.google.com/workspace/drive/api/guides/api-specific-auth.
- Le scope `drive` (accès complet) est **restreint**. Sans vérification : écran « app non vérifiée » et plafond de 100 nouveaux utilisateurs au total. Avec vérification : audit de sécurité tiers annuel. Sources : support.google.com/cloud/answer/7454865, developers.google.com/identity/protocols/oauth2/production-readiness/restricted-scope-verification.
- Une app qui n'utilise que des scopes non sensibles n'a pas à passer la vérification Google. Source : support.google.com/cloud/answer/13463073.
- En statut « Testing » (type External), les autorisations expirent après 7 jours et les testeurs sont plafonnés à 100. Source : support.google.com/cloud/answer/15549945.
- L'API Drive au palier Standard est gratuite, sans compte de facturation. Source : developers.google.com/workspace/drive/api/guides/limits.
- L'upload résumable est recommandé au-delà de 5 Mo. Source : developers.google.com/workspace/drive/api/guides/manage-uploads.

**Non vérifié** : avec `drive.file`, si l'utilisateur sélectionne un **dossier** dans le Picker, l'application peut-elle créer des fichiers dedans ? La documentation ne le dit pas. La tâche 1 (spike) tranche ce point avant tout développement.

## Goals / Non-Goals

**Goals:**

- Chaque membre exporte dans le dossier commun de la troupe, avec son propre quota Drive.
- L'ID du dossier commun est fixé en configuration.
- Aucun scope restreint si le spike confirme que le Picker suffit.
- Les tokens ne sont jamais stockés en clair.

**Non-Goals:**

- Se connecter à l'application avec Google. Le login Django et l'approbation admin restent la seule porte d'entrée ; le compte Google sert uniquement à l'export.
- Importer des photos depuis Drive.
- Exporter vers un Drive partagé Workspace (Shared Drive).

## Decisions

### Dossier commun fixé par ID

`GOOGLE_DRIVE_EXPORT_FOLDER_ID` (`.env`) contient l'ID du dossier commun. Chaque export crée dedans un sous-dossier, possédé par l'utilisateur qui exporte :

```
<dossier commun de la troupe>/
└── <nom de l'album> (<date de conversion>)/
    ├── photo1.jpg
    └── ...
```

Un nouvel export du même album crée un nouveau sous-dossier : aucun écrasement.

### Autorisation du dossier via le Google Picker (une fois par utilisateur)

Avec `drive.file`, l'application ne voit pas le dossier commun tant que l'utilisateur ne l'a pas choisi dans le Picker. Après la liaison du compte Google, l'application ouvre le Picker directement positionné sur le dossier commun. L'utilisateur le sélectionne d'un clic. Le serveur vérifie que l'ID choisi est bien `GOOGLE_DRIVE_EXPORT_FOLDER_ID`, puis enregistre `GoogleAccount.folder_authorized_at`.

Si Drive refuse plus tard l'accès au dossier (403/404), l'application efface `folder_authorized_at` et redemande la sélection.

Le Picker tourne côté navigateur. Il demande une clé API restreinte au domaine de l'application, l'ID du projet Google Cloud, et un access token court transmis à la page. Le refresh token ne quitte jamais le serveur.

### Plan B si le spike échoue : scope `drive` non vérifié

Si le Picker ne donne pas le droit d'écrire dans le dossier choisi, l'application demande le scope `drive` sans passer la vérification. Conséquences, acceptables pour une troupe :

- écran « app non vérifiée » à la liaison, à passer via « Paramètres avancés » ;
- plafond de 100 utilisateurs au total.

Le Picker disparaît alors : l'application écrit directement dans `GOOGLE_DRIVE_EXPORT_FOLDER_ID`.

### Liaison de compte OAuth

- Bibliothèque : `google-auth-oauthlib` (`Flow`), sans django-allauth : un seul fournisseur, pas de login social.
- Scopes : `openid`, `email`, `https://www.googleapis.com/auth/drive.file`.
- `access_type=offline`, `prompt=consent` pour obtenir un refresh token ; paramètre `state` lié à la session Django ; PKCE activé.
- Callback : `/google/callback/`, déclaré tel quel dans la console Google.
- Modèle `GoogleAccount(user OneToOne, google_email, refresh_token_encrypted, folder_authorized_at, linked_at)`.

### Chiffrement des tokens

`cryptography.fernet.Fernet` avec la clé `GOOGLE_TOKEN_ENCRYPTION_KEY` (`.env`). Le refresh token est chiffré avant écriture et déchiffré juste avant usage dans le worker. Sans clé configurée, les boutons Google sont masqués.

### Export dans le worker

- Statuts sur `Album` : `export_status` (`none`, `queued`, `exporting`, `completed`, `error`), `export_progress`, `export_folder_url`, `export_error`.
- `run_jobs` traite aussi les exports `queued`, avec la même reprise au démarrage que pour la conversion.
- Chaque image part en upload résumable (`MediaFileUpload(..., resumable=True)`).
- En cas d'erreur `invalid_grant` (token révoqué ou expiré), l'export passe en `error`, le `GoogleAccount` est marqué à relier et l'utilisateur voit « Reconnectez votre compte Google ».

### Écran de consentement Google

Type « External ». Passer en « In production » (bouton « Publish app ») dès la mise en service : en « Testing », les autorisations expirent après 7 jours et chaque utilisateur doit être déclaré testeur.

## Risks / Trade-offs

- Le propriétaire du dossier commun peut retirer le partage d'un membre : son export échoue en 403 et le Picker est redemandé, sans succès. Message : « Vous n'avez plus accès au dossier de la troupe. »
- Quota Drive plein chez le membre qui exporte : l'export passe en `error` avec un message explicite.
- Sans vérification de marque, l'écran de consentement n'affiche que le domaine de l'application, sans nom ni logo (support.google.com/cloud/answer/15549049). Pas d'écran « app non vérifiée » avec des scopes non sensibles. Acceptable pour une troupe ; vérification de marque possible plus tard.
- Perte de `GOOGLE_TOKEN_ENCRYPTION_KEY` : tous les utilisateurs doivent relier leur compte. Sauvegarder la clé avec le `.env`.

## Migration Plan

1. Spike (tâche 1) : confirmer l'écriture dans un dossier choisi via le Picker.
2. Créer le projet Google Cloud, le client OAuth et la clé API Picker (mainteneur).
3. Ajouter les variables au `.env` du serveur.
4. Déployer : migration `GoogleAccount` + champs d'export.
5. Rollback : redéployer la version précédente. Les tables ajoutées sont ignorées. Révoquer le client OAuth si besoin.

## Open Questions

- Exporter les images une par une (choix actuel) ou un seul ZIP dans Drive ?
