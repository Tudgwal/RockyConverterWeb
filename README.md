# Rocky Converter Web

Une application web Django pour la gestion et la conversion automatique d'albums photo avec Pillow (PIL).

## 📋 Description

Rocky Converter Web est une application qui permet aux utilisateurs de :
- Uploader des albums photo (fichiers individuels ou archives ZIP/TAR)
- Convertir automatiquement les images au format 1920x1080 avec Pillow
- Suivre le statut de conversion en temps réel
- Télécharger les albums convertis en ZIP
- Exporter les albums convertis dans le dossier Google Drive commun de la troupe
- Gérer les albums avec suppression automatique après 14 jours

## ✨ Fonctionnalités

- 🔐 **Système d'authentification** avec approbation d'utilisateurs
- 📤 **Upload flexible** : photos individuelles ou archives compressées
- 🖼️ **Conversion automatique** avec Pillow (redimensionnement 1920x1080)
- 📊 **Statuts de conversion** : En attente → Dans la file → En cours → Converti/Erreur
- ⚙️ **Worker de conversion** : les conversions tournent dans un service dédié (`manage.py run_jobs`), pas dans le serveur web
- 👤 **Albums privés** : chaque utilisateur ne voit que ses propres albums
- 📥 **Téléchargement ZIP** des albums convertis
- ☁️ **Export Google Drive** vers le dossier commun, rangé par année et date de séance (optionnel)
- 🗑️ **Nettoyage automatique** des anciens albums (cron job)
- 💾 **Support multi-formats** : JPG, PNG, TIFF, GIF, BMP, WebP
- 📦 **Archives supportées** : ZIP, TAR, TAR.GZ, TAR.BZ2

## 🛠️ Technologies

- **Backend** : Django 5.2 LTS, Python 3.12
- **Base de données** : SQLite (PostgreSQL/MySQL supportées)
- **Conversion d'images** : Pillow (Python Imaging Library)
- **Frontend** : HTML/CSS/JavaScript
- **Gestion des archives** : zipfile, tarfile (bibliothèques standard Python)
- **Configuration** : python-dotenv

## ⚙️ Configuration requise

Le projet utilise des variables d'environnement pour la configuration. **Un fichier `.env` est obligatoire**.

### Variables obligatoires :
- `SECRET_KEY` : Clé secrète Django (générer avec `get_random_secret_key()`)
- `DEBUG` : Mode debug (`True` pour développement, `False` pour production)

### Variables optionnelles :
- `ALLOWED_HOSTS` : Hosts autorisés (séparés par virgules)
- `DATABASE_URL` : URL de base de données (défaut: SQLite)
- `CLEANUP_DAYS` : Durée de rétention des albums (défaut: 14 jours)
- `EMAIL_*` : Configuration email pour les notifications
- `GOOGLE_*` : Export Google Drive (voir « Export Google Drive » plus bas)

## � Installation rapide

Le projet inclut un script d'installation automatique qui gère le développement et la production :

```bash
# Installation pour développement (par défaut)
./install.sh

# Installation pour production
./install.sh -e prod

# Voir toutes les options
./install.sh --help
```

### Options du script d'installation :
- `-e dev` : Installation pour développement (SQLite, DEBUG=True)
- `-e prod` : Installation pour production (SQLite, DEBUG=False, sécurité activée)
- `--no-env-file` : Ne pas créer automatiquement le fichier .env
- `--help` : Afficher l'aide

**Note** : SQLite est utilisé par défaut dans les deux modes. Vous pouvez modifier `DATABASE_URL` dans le fichier `.env` pour utiliser PostgreSQL ou MySQL si besoin.

## �📦 Installation manuelle

### Prérequis

```bash
# Installer Python 3.12+
sudo apt update
sudo apt install python3 python3-pip python3-venv

# Vérifier l'installation
python3 --version
```

### Configuration du projet

1. **Cloner et installer les dépendances**

```bash
# Cloner le projet
git clone <votre-repo>
cd RockyConverterWeb

# Installation automatique pour développement
./install.sh

# OU installation automatique pour production
./install.sh -e prod

# OU installation manuelle
# Créer l'environnement virtuel
python3 -m venv venv
source venv/bin/activate

# Installer les dépendances
# Développement
pip install -r requirements.txt

# Production (inclut gunicorn, psycopg2, etc.)
pip install -r requirements-production.txt
```

2. **Configuration de l'environnement**

```bash
# Copier le template
cp .env.example .env

# Générer une nouvelle clé secrète
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"
# Copier la clé générée dans le fichier .env
```

3. **Configuration de la base de données**

```bash
# Appliquer les migrations
python manage.py migrate

# Créer un superutilisateur
python manage.py createsuperuser
```

4. **Configuration des médias**

```bash
# Créer le dossier media
mkdir -p media/albums
chmod 755 media/albums
```

5. **Tester l'installation**

```bash
# Vérifier les dépendances
python check_dependencies.py

# Lancer le serveur de développement
python manage.py runserver

# Dans un second terminal : lancer le worker de conversion
# (sans lui, les albums restent « Dans la file de conversion »)
python manage.py run_jobs

# Accéder à l'application
# http://127.0.0.1:8000
```

6. **Lancer les tests**

```bash
SECRET_KEY=test python manage.py test converter
```

## ⚙️ Configuration de production

### 1. Variables d'environnement

Créer un fichier `.env` à partir du template :

```bash
# Copier le template
cp .env.example .env

# Générer une nouvelle clé secrète
python -c "from django.core.management.utils import get_random_secret_key; print(get_random_secret_key())"

# Éditer le fichier .env
nano .env
```

Exemple de configuration de production :
```bash
DEBUG=False
SECRET_KEY=votre-clé-secrète-très-longue-générée
ALLOWED_HOSTS=votre-domaine.com,www.votre-domaine.com
DATABASE_URL=sqlite:///db.sqlite3
CLEANUP_DAYS=14
```

**Pour une base de données plus robuste en production, vous pouvez utiliser :**
```bash
# PostgreSQL
DATABASE_URL=postgresql://user:password@localhost:5432/rockyconverter

# MySQL
DATABASE_URL=mysql://user:password@localhost:3306/rockyconverter
```

### 2. Serveur web et déploiement automatique

**Installation automatique (recommandée) :**
```bash
# Le script d'installation en mode production configure automatiquement :
# - Gunicorn avec configuration optimisée
# - Service systemd pour auto-démarrage (web + worker de conversion)
# - Configuration Nginx prête à l'emploi
./install.sh -e prod
```

**Configuration manuelle :**
```bash
# Installer Gunicorn (déjà inclus dans requirements-production.txt)
pip install gunicorn

# Tester Gunicorn
gunicorn --config gunicorn.conf.py RockyConverterWeb.wsgi:application

# Installer et configurer Nginx
sudo apt install nginx
sudo cp nginx.conf.example /etc/nginx/sites-available/rockyconverter
sudo nano /etc/nginx/sites-available/rockyconverter  # Personnaliser
sudo ln -s /etc/nginx/sites-available/rockyconverter /etc/nginx/sites-enabled/
sudo nginx -t && sudo systemctl restart nginx

# Configurer le service systemd
sudo cp rockyconverter.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable rockyconverter
sudo systemctl start rockyconverter

# Configurer le worker de conversion (voir section 3)
sudo cp rockyconverter-worker.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now rockyconverter-worker
```

**Les fichiers fournis :**
- `gunicorn.conf.py` : Configuration Gunicorn optimisée
- `rockyconverter.service` : Service systemd pour auto-démarrage
- `rockyconverter-worker.service` : Service systemd du worker de conversion
- `nginx.conf.example` : Configuration Nginx sécurisée avec support 5GB uploads

### 3. Worker de conversion (obligatoire)

Les conversions ne tournent plus dans le serveur web. Le bouton « Convertir » met l'album en file ; le service `rockyconverter-worker` traite la file, un album à la fois.

- Si le worker est arrêté, les albums restent « Dans la file de conversion ».
- Si le worker s'arrête pendant une conversion, l'album passe en « Erreur » au redémarrage du worker, avec le message « Conversion interrompue ». Il suffit de relancer la conversion.

Installation sur un serveur existant :

```bash
# 1. Mettre à jour le code et la base
git pull
source venv/bin/activate
python manage.py migrate

# 2. Adapter User, Group, WorkingDirectory et les chemins du fichier
nano rockyconverter-worker.service

# 3. Installer et démarrer le service
sudo cp rockyconverter-worker.service /etc/systemd/system/
sudo systemctl daemon-reload
sudo systemctl enable --now rockyconverter-worker

# 4. Redémarrer le service web
sudo systemctl restart rockyconverter

# 5. Vérifier
sudo systemctl status rockyconverter-worker
sudo journalctl -u rockyconverter-worker -f
```

Le worker doit tourner avec le même utilisateur que le service web : il écrit dans `media/` et dans la base SQLite.

### 4. Export Google Drive (optionnel)

Les membres envoient leurs albums convertis dans le dossier commun de la troupe avec les **comptes Google de la troupe**, reliés une fois par un administrateur. Les membres ne se connectent jamais à Google. Les fichiers comptent dans le quota du compte utilisé.

**Comptes de la troupe** : admin Django, **Converter → Comptes Google de la troupe**, bouton « Relier un compte Google », choisir le compte chez Google et accepter. Chaque compte doit pouvoir modifier le dossier commun. Le premier compte relié est prioritaire ; action « Rendre prioritaire » pour changer. À l'export, le membre choisit le compte, le prioritaire étant présélectionné. Si le Drive du compte est plein, l'export continue avec l'autre compte, le prioritaire d'abord. Supprimer un compte dans l'admin révoque son accès.

Rangement : `<dossier commun>/<année>/<date de séance>/`, qui contient `Toutes les photos/`, `Photos converties/` (les photos exportées), `Exclues/` et `Selection/` (avec `Insta/` et `Facebook/`).

L'export est réservé aux utilisateurs autorisés : dans l'admin Django, **Converter → User profiles**, cocher « Export Google Drive autorisé » (ou action « Autoriser l'export Google Drive »). C'est distinct de l'approbation du compte.

Sans les variables `GOOGLE_*`, les boutons Google n'apparaissent pas.

**Côté Google Cloud** (gratuit, une seule fois) :

1. Créer un projet sur https://console.cloud.google.com et activer l'**API Google Drive**.
2. Écran de consentement OAuth : type **External**, scopes `openid`, `email` et `.../auth/drive.file` uniquement. Ce sont des scopes non sensibles : pas de vérification Google.
3. Identifiants → **ID client OAuth**, type « Application Web ». URI de redirection autorisée : `https://votre-domaine.com/google/callback/` (et `http://localhost:8000/google/callback/` pour le développement).
4. Cliquer sur **« Publish app »** pour passer en production. En mode « Testing », l'accès de chaque membre expire au bout de 7 jours.

**Côté serveur**, dans `.env` :

```bash
GOOGLE_OAUTH_CLIENT_ID=...apps.googleusercontent.com
GOOGLE_OAUTH_CLIENT_SECRET=...
GOOGLE_OAUTH_REDIRECT_URI=https://votre-domaine.com/google/callback/
# ID du dossier commun : la fin de son URL, après /folders/
GOOGLE_DRIVE_EXPORT_FOLDER_ID=...
# Clé de chiffrement des tokens Google, à générer une fois :
# venv/bin/python -c "from cryptography.fernet import Fernet; print(Fernet.generate_key().decode())"
GOOGLE_TOKEN_ENCRYPTION_KEY=...
```

Puis `python manage.py migrate` et redémarrage des services `rockyconverter` et `rockyconverter-worker` (le worker fait aussi les exports).

⚠️ **Sauvegarder `GOOGLE_TOKEN_ENCRYPTION_KEY`** avec le `.env` : si elle est perdue ou changée, il faut relier à nouveau les comptes de la troupe. **Sauvegarder aussi `db.sqlite3`** : elle contient les ID des dossiers d'année et de séance ; sans eux, l'application recrée des dossiers en double.

Fonctionnement à connaître :

- L'application ne voit dans le Drive que les dossiers qu'elle a créés avec le compte utilisé (scope `drive.file`). Elle ne peut donc pas savoir si un dossier d'année existe déjà : au premier export d'une année, elle demande à l'utilisateur de le créer ou de coller l'URL du dossier existant. La réponse vaut ensuite pour toute la troupe.
- Seuls les albums créés avec une date de séance sont exportables. Un album exporté avec succès affiche un lien « Voir dans Drive » et ne se réexporte pas.

## �️ Désinstallation

Le projet inclut un script de désinstallation automatique qui nettoie proprement tous les composants installés.

### Script de désinstallation rapide

```bash
# Désinstallation interactive (avec confirmation)
./uninstall.sh

# Désinstallation forcée (sans confirmation)
./uninstall.sh --force

# Garder les données utilisateur (base de données et médias)
./uninstall.sh --keep-data

# Ne pas supprimer l'environnement virtuel
./uninstall.sh --no-venv

# Voir toutes les options
./uninstall.sh --help
```

### Options du script de désinstallation

- `-f, --force` : Désinstallation sans confirmation
- `-k, --keep-data` : Conserver les données utilisateur (base de données, médias)
- `--no-venv` : Ne pas supprimer l'environnement virtuel Python
- `-h, --help` : Afficher l'aide complète

### Ce qui est supprimé

Le script de désinstallation supprime automatiquement :

**Services et processus** :
- Service systemd `rockyconverter` (si configuré)
- Service systemd `rockyconverter-worker` (si configuré)
- Processus Django en cours d'exécution
- Processus Gunicorn

**Fichiers système** :
- Services systemd (`/etc/systemd/system/rockyconverter.service` et `rockyconverter-worker.service`)
- Logs système (`/var/log/rocky_converter*.log`)

**Données et configuration** :
- Base de données (`db.sqlite3`)
- Fichier de configuration (`.env`)
- Cache Python (`__pycache__/`, `*.pyc`)
- Logs locaux (`logs/`, `*.log`)
- Fichiers média (`media/albums/*`)

**Tâches programmées** :
- Tâches cron pour le nettoyage automatique

**Environnement de développement** :
- Environnement virtuel Python (`venv/`)
- Fichiers temporaires

### Sauvegarde automatique

Avant la désinstallation, le script crée automatiquement une sauvegarde dans :
```
~/rocky_converter_backup_YYYYMMDD_HHMMSS/
```

La sauvegarde contient :
- Configuration (`.env`)
- Base de données (`db.sqlite3`)
- Médias (si < 100MB)

### Désinstallation manuelle

Si vous préférez désinstaller manuellement :

```bash
# 1. Arrêter les services
sudo systemctl stop rockyconverter rockyconverter-worker
sudo systemctl disable rockyconverter rockyconverter-worker

# 2. Supprimer les tâches cron
crontab -e
# Supprimer les lignes contenant cleanup_cron.sh

# 3. Supprimer les fichiers système
sudo rm -f /etc/systemd/system/rockyconverter.service
sudo rm -f /etc/systemd/system/rockyconverter-worker.service
sudo rm -f /var/log/rocky_converter*.log
sudo systemctl daemon-reload

# 4. Supprimer les données (optionnel)
rm -f db.sqlite3 .env
rm -rf media/albums/* logs/ __pycache__/

# 5. Supprimer l'environnement virtuel
rm -rf venv/

# 6. Supprimer le dossier du projet
cd ..
rm -rf RockyConverterWeb/
```

## �🕐 Configuration du Cron Job (Nettoyage automatique)

### 1. Script de nettoyage

Le projet inclut un script `cleanup_cron.sh` qui supprime automatiquement les albums de plus de 14 jours.

### 2. Configuration du cron

```bash
# Ouvrir la crontab
crontab -e

# Ajouter cette ligne pour exécuter le nettoyage tous les jours à 02:00
0 2 * * * /path/to/RockyConverterWeb/cleanup_cron.sh

# Exemple complet :
0 2 * * * /home/user/RockyConverterWeb/cleanup_cron.sh
```

### 3. Personnalisation du nettoyage

Modifier le script `cleanup_cron.sh` :

```bash
# Configuration dans cleanup_cron.sh
DAYS_TO_KEEP=14  # Changer pour modifier la durée de rétention
LOG_FILE="/home/user/rocky_converter_cleanup.log"  # Chemin du log
```

### 4. Commandes manuelles de nettoyage

```bash
# Mode dry-run (voir ce qui serait supprimé)
python manage.py cleanup_old_albums --dry-run

# Supprimer les albums de plus de 14 jours
python manage.py cleanup_old_albums --days=14

# Supprimer les albums de plus de 7 jours
python manage.py cleanup_old_albums --days=7
```

## 🔧 Administration

### Gestion des utilisateurs

1. Accéder à l'admin Django : `http://votre-domaine.com/admin/`
2. Aller dans **Converter → User profiles**
3. Approuver les nouveaux utilisateurs en cochant "Approved"

### Albums et propriétaires

- Chaque album appartient à l'utilisateur qui l'a créé ; les autres utilisateurs ne le voient pas.
- Les albums créés avant cette fonctionnalité n'ont pas de propriétaire : seuls les comptes staff les voient. Pour les rendre à quelqu'un, renseigner le champ « Owner » de l'album dans l'admin Django.
- Les nouveaux albums sont stockés dans `media/albums/<id>/`. Le nom de l'album n'est qu'un libellé.

### Monitoring

```bash
# Voir les logs de nettoyage
tail -f /home/user/rocky_converter_cleanup.log

# Statistiques des albums
python manage.py shell -c "
from converter.models import Album
print(f'Total albums: {Album.objects.count()}')
print(f'En attente: {Album.objects.filter(conversion_status=\"pending\").count()}')
print(f'Dans la file: {Album.objects.filter(conversion_status=\"queued\").count()}')
print(f'Convertis: {Album.objects.filter(conversion_status=\"completed\").count()}')
"
```

## 🚀 Utilisation

### Pour les utilisateurs

1. **Inscription** : Créer un compte (nécessite approbation admin)
2. **Upload** : Cliquer sur "Nouvel album", saisir la date de la séance (AAAA-MM-JJ) et uploader des photos
3. **Conversion** : Cliquer sur "Convertir" pour mettre l'album dans la file de conversion
4. **Téléchargement** : Une fois converti, télécharger l'album en ZIP
5. **Export Drive** (si configuré et autorisé) : « Exporter vers Drive » sur un album converti, puis choix du compte de la troupe
6. **Statuts** :
   - ⏳ **En attente** : Album uploadé, pas encore converti
   - ⏳ **Dans la file de conversion** : En attente du worker
   - 🔄 **En cours de conversion** : Conversion en cours
   - ✅ **Converti** : Prêt à télécharger
   - ❌ **Erreur** : Problème lors de la conversion

### Formats supportés

**Images** : JPG, JPEG, PNG, TIFF, GIF, BMP, WebP  
**Archives** : ZIP, TAR, TAR.GZ, TGZ, TAR.BZ2

## 🐛 Dépannage

### Problèmes courants

**Albums bloqués « Dans la file de conversion »** :
```bash
# Le worker tourne-t-il ?
sudo systemctl status rockyconverter-worker
sudo journalctl -u rockyconverter-worker -n 50
```

**Erreur de conversion d'images** :
```bash
# Vérifier que Pillow est bien installé
pip list | grep -i pillow

# Réinstaller Pillow si nécessaire
pip install --upgrade Pillow
```

**Permissions de fichiers** :
```bash
chmod 755 media/albums
chown -R www-data:www-data media/  # Pour Apache/Nginx
```

**Espace disque** :
```bash
# Vérifier l'espace disponible
df -h

# Nettoyer manuellement les anciens albums
python manage.py cleanup_old_albums --days=7
```

### Logs utiles

```bash
# Logs Django (mode debug)
tail -f nohup.out

# Logs de nettoyage
tail -f /home/user/rocky_converter_cleanup.log

# Logs du serveur web
tail -f /var/log/nginx/error.log
```

## 📁 Structure du projet

```
RockyConverterWeb/
├── converter/                 # Application principale
│   ├── management/commands/   # Commandes Django (cleanup_old_albums, run_jobs)
│   ├── migrations/           # Migrations de base de données
│   ├── templates/            # Templates HTML
│   ├── tests/               # Tests (python manage.py test converter)
│   ├── views/               # Vues web
│   ├── jobs.py              # Conversion des albums (exécutée par le worker)
│   ├── storage.py           # Stockage des albums et extraction d'archives
│   ├── models.py            # Modèles de données
│   └── urls.py              # URLs de l'application
├── RockyConverterWeb/        # Configuration Django
├── media/albums/            # Stockage des albums uploadés
├── cleanup_cron.sh          # Script de nettoyage automatique
├── requirements.txt         # Dépendances Python
└── manage.py               # Script de gestion Django
```


---

**Auteur** : Développé avec ❤️ pour la troupe TheTimeSlips
