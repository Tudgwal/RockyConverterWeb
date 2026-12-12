"""Export d'un album converti vers le dossier Drive commun :
<dossier commun>/<année>/<date de séance>/Photos converties/.

Exécuté par le worker `run_jobs`. Les ID des dossiers créés sont gardés dans `DriveFolder`
(voir design.md : avec drive.file, un compte ne voit pas les dossiers créés par un autre).
"""
import json
import logging
import mimetypes
import os
import re
from urllib.parse import parse_qs, urlparse

from django.conf import settings
from google.auth.exceptions import RefreshError
from google.oauth2.credentials import Credentials
from googleapiclient.discovery import build
from googleapiclient.errors import HttpError
from googleapiclient.http import MediaFileUpload

from . import google_account
from .jobs import AlbumDeleted, _update_album
from .models import Album, DriveFolder, GoogleAccount
from .storage import is_image_file, safe_album_path

logger = logging.getLogger(__name__)

FOLDER_MIME_TYPE = 'application/vnd.google-apps.folder'
RELINK_MESSAGE = 'Le compte Google {email} n\'est plus autorisé : un administrateur doit le relier à nouveau.'
NO_ACCOUNT_MESSAGE = 'Aucun compte Google de la troupe n\'est relié : prévenez un administrateur.'
NO_ACCESS_MESSAGE = 'Ce compte Google n\'a pas accès au dossier de la troupe.'
QUOTA_MESSAGE = 'Espace Drive insuffisant sur les comptes Google de la troupe.'
QUOTA_REASONS = {'storageQuotaExceeded', 'quotaExceeded'}
INTERRUPTED_MESSAGE = 'Export interrompu (arrêt du worker). Relancez l\'export.'
NOT_ALLOWED_MESSAGE = 'Export Google Drive non autorisé pour votre compte : demandez l\'accès à un administrateur.'

# Arborescence d'un dossier de séance, parents avant enfants. Les photos vont dans PHOTOS_FOLDER.
PHOTOS_FOLDER = 'Photos converties'
SESSION_TREE = ['Toutes les photos', PHOTOS_FOLDER, 'Exclues', 'Selection', 'Selection/Insta', 'Selection/Facebook']

DRIVE_HOSTS = {'drive.google.com'}
DRIVE_FOLDER_PATH = re.compile(r'^/drive/(?:u/\d+/)?folders/([A-Za-z0-9_-]{10,})/?$')
DRIVE_ID = re.compile(r'^[A-Za-z0-9_-]{10,}$')


class ExportError(Exception):
    """Erreur d'export à afficher telle quelle à l'utilisateur."""


def folder_id_from_url(url):
    """ID d'un dossier depuis son URL drive.google.com, ou None si l'URL n'en est pas une."""
    parsed = urlparse((url or '').strip())
    if parsed.scheme not in ('http', 'https') or parsed.hostname not in DRIVE_HOSTS:
        return None
    match = DRIVE_FOLDER_PATH.match(parsed.path)
    if match:
        return match.group(1)
    if parsed.path in ('/open', '/drive/folders') or parsed.path.startswith('/drive/'):
        folder_id = parse_qs(parsed.query).get('id', [''])[0]
        if DRIVE_ID.match(folder_id):
            return folder_id
    return None


def folder_url(folder_id):
    return f'https://drive.google.com/drive/folders/{folder_id}'


def drive_export_enabled():
    return google_account.google_link_enabled() and bool(settings.GOOGLE_DRIVE_EXPORT_FOLDER_ID)


class DriveClient:
    """Les deux appels Drive utilisés par l'export, au nom d'un utilisateur."""

    def __init__(self, account):
        credentials = Credentials(
            None,
            refresh_token=google_account.decrypt_token(account.refresh_token_encrypted),
            token_uri='https://oauth2.googleapis.com/token',
            client_id=settings.GOOGLE_OAUTH_CLIENT_ID,
            client_secret=settings.GOOGLE_OAUTH_CLIENT_SECRET,
            scopes=google_account.SCOPES,
        )
        self.service = build('drive', 'v3', credentials=credentials, cache_discovery=False)

    def create_folder(self, name, parent_id):
        body = {'name': name, 'mimeType': FOLDER_MIME_TYPE, 'parents': [parent_id]}
        return self.service.files().create(body=body, fields='id').execute()['id']

    def upload(self, path, parent_id):
        mimetype = mimetypes.guess_type(path)[0] or 'application/octet-stream'
        media = MediaFileUpload(path, mimetype=mimetype, resumable=True)
        request = self.service.files().create(
            body={'name': os.path.basename(path), 'parents': [parent_id]}, media_body=media, fields='id')
        response = None
        while response is None:
            _status, response = request.next_chunk()
        return response['id']


def _status(error):
    return error.resp.status if getattr(error, 'resp', None) is not None else None


def _reasons(error):
    try:
        data = json.loads(error.content.decode('utf-8'))
        return {item.get('reason') for item in data['error'].get('errors', [])}
    except (ValueError, KeyError, TypeError, AttributeError):
        return set()


def _year_folder(client, album):
    year = album.session_year
    entry = DriveFolder.objects.filter(path=year).first()
    if entry:
        return entry.drive_id
    if not album.export_create_year:
        raise ExportError(f'Dossier {year} inconnu : relancez l\'export pour l\'indiquer.')
    try:
        drive_id = client.create_folder(year, settings.GOOGLE_DRIVE_EXPORT_FOLDER_ID)
    except HttpError as error:
        if _status(error) in (403, 404):
            raise ExportError(NO_ACCESS_MESSAGE) from error
        raise
    DriveFolder.objects.update_or_create(path=year, defaults={'drive_id': drive_id, 'created_by': album.owner})
    return drive_id


def _session_path(album):
    return f'{album.session_year}/{album.session_date.isoformat()}'


def _session_folder(client, album, recreate=False):
    year = album.session_year
    path = _session_path(album)
    entry = DriveFolder.objects.filter(path=path).first()
    if entry and not recreate:
        return entry.drive_id
    # Nouveau dossier de séance : ses anciens sous-dossiers enregistrés n'existent plus
    DriveFolder.objects.filter(path__startswith=f'{path}/').delete()
    year_id = _year_folder(client, album)
    try:
        drive_id = client.create_folder(album.session_date.isoformat(), year_id)
    except HttpError as error:
        if _status(error) == 404:
            # Dossier d'année supprimé ou URL erronée : on l'oublie, la question sera reposée
            DriveFolder.objects.filter(path=year).delete()
            raise ExportError(f'Dossier {year} introuvable dans Drive : relancez l\'export pour l\'indiquer.') from error
        if _status(error) == 403:
            raise ExportError(NO_ACCESS_MESSAGE) from error
        raise
    DriveFolder.objects.update_or_create(path=path, defaults={'drive_id': drive_id, 'created_by': album.owner})
    return drive_id


def _create_session_tree(client, album, session_id):
    """Crée les sous-dossiers de séance pas encore enregistrés. Retourne l'ID de « Photos converties »."""
    session_path = _session_path(album)
    ids = {'': session_id}
    for relative in SESSION_TREE:
        path = f'{session_path}/{relative}'
        entry = DriveFolder.objects.filter(path=path).first()
        if entry is None:
            parent, _, name = relative.rpartition('/')
            entry, _created = DriveFolder.objects.update_or_create(
                path=path,
                defaults={'drive_id': client.create_folder(name, ids[parent]), 'created_by': album.owner})
        ids[relative] = entry.drive_id
    return ids[PHOTOS_FOLDER]


def _photos_folder(client, album, recreate=False):
    """ID du dossier « Photos converties » de la séance, créé avec l'arborescence au besoin."""
    path = f'{_session_path(album)}/{PHOTOS_FOLDER}'
    if recreate:
        DriveFolder.objects.filter(path=path).delete()
    entry = DriveFolder.objects.filter(path=path).first()
    if entry:
        return entry.drive_id
    session_id = _session_folder(client, album)
    try:
        return _create_session_tree(client, album, session_id)
    except HttpError as error:
        if _status(error) != 404:
            raise
        # Dossier de séance supprimé à la main : on le recrée avec son arborescence
        session_id = _session_folder(client, album, recreate=True)
        return _create_session_tree(client, album, session_id)


def _album_files(album):
    album_dir = safe_album_path(album.old_path)
    if not os.path.isdir(album_dir):
        raise ExportError('Les fichiers de l\'album n\'existent plus sur le serveur.')
    files = sorted(os.path.join(album_dir, name) for name in os.listdir(album_dir) if is_image_file(name))
    if not files:
        raise ExportError('Aucune image à exporter.')
    return files


def _accounts_in_order(album):
    """Compte choisi d'abord, puis les autres comptes de la troupe, le prioritaire en tête."""
    chosen = album.export_account or GoogleAccount.objects.first()
    if chosen is None:
        raise ExportError(NO_ACCOUNT_MESSAGE)
    return [chosen] + list(GoogleAccount.objects.exclude(id=chosen.id))


def _is_quota_error(error):
    return isinstance(error, HttpError) and bool(_reasons(error) & QUOTA_REASONS)


def _upload(client, album, path, photos_id):
    """Envoie un fichier. Retourne l'ID du dossier photos, recréé si on l'a supprimé à la main."""
    try:
        client.upload(path, photos_id)
    except HttpError as error:
        if _status(error) != 404:
            raise
        photos_id = _photos_folder(client, album, recreate=True)
        client.upload(path, photos_id)
    return photos_id


def export_album(album, make_client=None):
    """Exporte un album déjà passé en `exporting`. Termine en `completed` ou `error`.

    Si le Drive du compte utilisé est plein, l'export reprend le fichier avec le compte suivant.
    """
    make_client = make_client or DriveClient
    current = {'account': None}
    try:
        if not album.session_date:
            raise ExportError('Album sans date de séance : export impossible.')
        if not google_account.google_allowed(album.owner):
            raise ExportError(NOT_ALLOWED_MESSAGE)
        files = _album_files(album)
        accounts = _accounts_in_order(album)
        current['account'] = accounts.pop(0)
        client = make_client(current['account'])
        photos_id = _photos_folder(client, album)

        for index, path in enumerate(files):
            while True:
                try:
                    photos_id = _upload(client, album, path, photos_id)
                    break
                except HttpError as error:
                    if not _is_quota_error(error) or not accounts:
                        raise
                    logger.info("Drive de %s plein : bascule sur %s",
                                current['account'].google_email, accounts[0].google_email)
                    current['account'] = accounts.pop(0)
                    client = make_client(current['account'])
            _update_album(album, export_progress=((index + 1) * 100) // len(files),
                          export_account=current['account'])

        session_id = DriveFolder.objects.get(path=_session_path(album)).drive_id
        _update_album(album, export_status='completed', export_progress=100,
                      export_folder_url=folder_url(session_id), export_error='')
    except AlbumDeleted:
        logger.info("Album %s supprimé pendant son export : abandon", album.id)
    except Exception as error:
        message = _error_message(error, album, current['account'])
        logger.warning("Export de l'album %s en erreur : %s", album.id, message)
        try:
            _update_album(album, export_status='error', export_error=message[:255])
        except AlbumDeleted:
            logger.info("Album %s supprimé pendant son export : abandon", album.id)


def _error_message(error, album, account):
    if isinstance(error, ExportError):
        return str(error)
    if isinstance(error, RefreshError):
        # Token révoqué ou expiré : un administrateur doit relier à nouveau ce compte de la troupe
        email = account.google_email if account else ''
        return RELINK_MESSAGE.format(email=email)
    if isinstance(error, HttpError):
        if _is_quota_error(error):
            return QUOTA_MESSAGE
        if _status(error) in (403, 404):
            return NO_ACCESS_MESSAGE
        return f'Erreur Google Drive (HTTP {_status(error)}). Réessayez plus tard.'
    logger.exception("Erreur inattendue pendant l'export de l'album %s", album.id)
    return 'Erreur inattendue pendant l\'export. Réessayez plus tard.'


def recover_interrupted_exports():
    """Passe en `error` les exports restés en `exporting` (worker arrêté en cours de route)."""
    return Album.objects.filter(export_status='exporting').update(
        export_status='error', export_error=INTERRUPTED_MESSAGE)


def claim_next_export():
    """Prend l'export `queued` le plus ancien et le passe en `exporting`. Retourne None si la file est vide."""
    for album_id in Album.objects.filter(export_status='queued').order_by('id').values_list('id', flat=True):
        claimed = Album.objects.filter(id=album_id, export_status='queued').update(
            export_status='exporting', export_progress=0, export_error='')
        if claimed:
            return Album.objects.get(id=album_id)
    return None
