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

Fait **vérifié par test** (spike du 2026-12-12, tâche 1.1), non documenté par Google :

- Avec le seul scope `drive.file`, un compte membre à qui le dossier commun est partagé en éditeur crée un fichier dans ce dossier par `files.create` avec `parents=[<ID du dossier>]`, **sans** passer par le Google Picker : HTTP 200.
- Le fichier créé a pour `owners` le compte membre : il compte dans le quota du membre.
- Même résultat avec le compte propriétaire du dossier.
- Page de test : commit `359bdda` (`openspec/changes/add-google-drive-export/spike/index.html`).

## Goals / Non-Goals

**Goals:**

- Chaque membre exporte dans le dossier commun de la troupe, avec son propre quota Drive.
- L'ID du dossier commun est fixé en configuration.
- Aucun scope sensible ou restreint : `drive.file` seulement.
- Les tokens ne sont jamais stockés en clair.

**Non-Goals:**

- Se connecter à l'application avec Google. Le login Django et l'approbation admin restent la seule porte d'entrée ; le compte Google sert uniquement à l'export.
- Importer des photos depuis Drive.
- Exporter vers un Drive partagé Workspace (Shared Drive).

## Decisions

### Dossier commun fixé par ID

`GOOGLE_DRIVE_EXPORT_FOLDER_ID` (`.env`) contient l'ID du dossier commun (« Générale »). Les exports sont rangés par année, puis par date de séance :

```
Générale/
└── 2026/
    └── 2026-02-14/
        ├── P1760451.JPG   (exporté par le membre A)
        └── IMG_0042.JPG   (exporté par le membre B)
```

- La date de séance est saisie à l'upload, au format `YYYY-MM-DD` ; elle remplace le nom libre de l'album.
- Deux membres qui exportent la même séance écrivent dans le même dossier de séance.
- Chaque fichier reste possédé par le membre qui l'exporte, donc compté dans son quota.
- Les albums créés avant le champ date n'ont pas de date de séance : ils ne sont pas exportables.
- Un album exporté avec succès ne se réexporte pas : le bouton est remplacé par le lien vers le dossier. Un export en erreur peut être relancé.

### Registre des dossiers Drive en base

Fait vérifié par test (spike 2, 2026-12-12) : avec `drive.file`, un compte ne **voit** pas un dossier créé via l'application par un autre compte (`files.list` vide), mais il **écrit** dedans par son ID (création de sous-dossier et de fichier : HTTP 200).

L'application ne peut donc pas savoir si un dossier existe dans le Drive : elle ne cherche jamais un dossier par son nom. Elle garde les ID dans un modèle `DriveFolder(path unique, drive_id, created_by, created_at)`, où `path` vaut `2026` ou `2026/2026-02-14`.

**Dossier d'année : l'utilisateur tranche, une fois par année.**

1. Si l'année est connue en base, l'export l'utilise sans rien demander.
2. Sinon, la demande d'export affiche : « Le dossier 2026 n'est pas encore connu. » avec deux choix :
   - « Il n'existe pas » : l'export crée `2026` dans le dossier commun et enregistre son ID ;
   - « Il existe déjà » : l'utilisateur colle l'URL du dossier ; le serveur en extrait l'ID et l'enregistre.
3. Formats d'URL acceptés : `…/drive/folders/<ID>`, `…/drive/u/<n>/folders/<ID>`, `…?id=<ID>` sur `drive.google.com`. Toute autre URL est refusée avec un message.
4. L'application ne peut pas vérifier le nom du dossier collé. Si Drive répond 404 sur l'ID d'année, l'export passe en `error`, l'entrée est supprimée du registre et la question est reposée au prochain export.

**Dossier de séance : création automatique.** S'il n'est pas en base, l'export le crée dans le dossier d'année et enregistre son ID. S'il répond 404, l'export le recrée et met à jour l'ID. Un dossier de séance créé à la main n'est pas détecté : l'application en crée un second du même nom.

Un seul worker traite les exports, un par un : pas de création concurrente du même dossier. Renommer un dossier dans Drive ne casse rien, l'ID ne change pas.

### Écriture directe dans le dossier commun, sans Picker

L'export crée ou réutilise les dossiers d'année et de séance sous `GOOGLE_DRIVE_EXPORT_FOLDER_ID` (voir le registre ci-dessus), puis envoie les images dans le dossier de séance. Aucune étape de sélection du dossier n'est demandée à l'utilisateur, et aucune clé API ni page côté navigateur n'est nécessaire.

Si Drive refuse l'accès au dossier commun (403/404), l'export passe en `error` avec « Vous n'avez plus accès au dossier de la troupe ».

### Plans de secours si Google change ce comportement

Le spike repose sur un comportement non documenté. Si l'écriture directe se met à échouer alors que le partage est bon :

1. Réintroduire le Google Picker : chaque utilisateur sélectionne une fois le dossier commun (clé API Picker, numéro de projet, access token court transmis à la page). La page du spike sert de point de départ.
2. Sinon, scope `drive` non vérifié : écran « app non vérifiée » à passer via « Paramètres avancés », plafond de 100 utilisateurs au total.

### Liaison de compte OAuth

- Bibliothèque : `google-auth-oauthlib` (`Flow`), sans django-allauth : un seul fournisseur, pas de login social.
- Scopes : `openid`, `email`, `https://www.googleapis.com/auth/drive.file`.
- `access_type=offline`, `prompt=consent` pour obtenir un refresh token ; paramètre `state` lié à la session Django ; PKCE activé.
- Callback : `/google/callback/`, déclaré tel quel dans la console Google.
- Modèle `GoogleAccount(user OneToOne, google_email, refresh_token_encrypted, linked_at)`.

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

- Le propriétaire du dossier commun peut retirer le partage d'un membre : son export échoue en 403/404. Message : « Vous n'avez plus accès au dossier de la troupe. »
- L'écriture directe repose sur un comportement Drive non documenté (voir « Plans de secours »).
- Deux membres qui exportent des photos de même nom pour la même séance : Drive garde les deux fichiers sous le même nom. Acceptable ; pas de renommage.
- Le registre `DriveFolder` vit dans la base de l'application : la perdre fait recréer des dossiers d'année et de séance en double. Il est sauvegardé avec `db.sqlite3`.
- Quota Drive plein chez le membre qui exporte : l'export passe en `error` avec un message explicite.
- Sans vérification de marque, l'écran de consentement n'affiche que le domaine de l'application, sans nom ni logo (support.google.com/cloud/answer/15549049). Pas d'écran « app non vérifiée » avec des scopes non sensibles. Acceptable pour une troupe ; vérification de marque possible plus tard.
- Perte de `GOOGLE_TOKEN_ENCRYPTION_KEY` : tous les utilisateurs doivent relier leur compte. Sauvegarder la clé avec le `.env`.

## Migration Plan

1. Spike (tâche 1) : fait, écriture directe confirmée.
2. Créer le projet Google Cloud et le client OAuth (mainteneur).
3. Ajouter les variables au `.env` du serveur.
4. Déployer : migration `GoogleAccount` + champs d'export.
5. Rollback : redéployer la version précédente. Les tables ajoutées sont ignorées. Révoquer le client OAuth si besoin.

## Open Questions

Aucune. Les images sont exportées une par une, sans ZIP.
