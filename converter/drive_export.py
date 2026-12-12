"""Export d'un album converti vers le dossier Drive commun : <dossier commun>/<année>/<date de séance>/.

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
RELINK_MESSAGE = 'Reconnectez votre compte Google.'
NO_ACCESS_MESSAGE = 'Vous n\'avez plus accès au dossier de la troupe.'
QUOTA_MESSAGE = 'Espace Drive insuffisant sur votre compte Google.'
INTERRUPTED_MESSAGE = 'Export interrompu (arrêt du worker). Relancez l\'export.'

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


def _session_folder(client, album, recreate=False):
    year = album.session_year
    path = f'{year}/{album.session_date.isoformat()}'
    entry = DriveFolder.objects.filter(path=path).first()
    if entry and not recreate:
        return entry.drive_id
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


def _album_files(album):
    album_dir = safe_album_path(album.old_path)
    if not os.path.isdir(album_dir):
        raise ExportError('Les fichiers de l\'album n\'existent plus sur le serveur.')
    files = sorted(os.path.join(album_dir, name) for name in os.listdir(album_dir) if is_image_file(name))
    if not files:
        raise ExportError('Aucune image à exporter.')
    return files


def export_album(album, make_client=None):
    """Exporte un album déjà passé en `exporting`. Termine en `completed` ou `error`."""
    make_client = make_client or DriveClient
    try:
        if not album.session_date:
            raise ExportError('Album sans date de séance : export impossible.')
        account = GoogleAccount.objects.filter(user=album.owner).first()
        if account is None:
            raise ExportError(RELINK_MESSAGE)
        files = _album_files(album)
        client = make_client(account)
        session_id = _session_folder(client, album)

        for index, path in enumerate(files):
            try:
                client.upload(path, session_id)
            except HttpError as error:
                if _status(error) != 404:
                    raise
                # Dossier de séance supprimé à la main : on le recrée une fois
                session_id = _session_folder(client, album, recreate=True)
                client.upload(path, session_id)
            _update_album(album, export_progress=((index + 1) * 100) // len(files))

        _update_album(album, export_status='completed', export_progress=100,
                      export_folder_url=folder_url(session_id), export_error='')
    except AlbumDeleted:
        logger.info("Album %s supprimé pendant son export : abandon", album.id)
    except Exception as error:
        message = _error_message(error, album)
        logger.warning("Export de l'album %s en erreur : %s", album.id, message)
        try:
            _update_album(album, export_status='error', export_error=message[:255])
        except AlbumDeleted:
            logger.info("Album %s supprimé pendant son export : abandon", album.id)


def _error_message(error, album):
    if isinstance(error, ExportError):
        return str(error)
    if isinstance(error, RefreshError):
        # Token révoqué ou expiré : la liaison ne sert plus, l'utilisateur doit relier son compte
        GoogleAccount.objects.filter(user=album.owner).delete()
        return RELINK_MESSAGE
    if isinstance(error, HttpError):
        reasons = _reasons(error)
        if reasons & {'storageQuotaExceeded', 'quotaExceeded'}:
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
