"""Vues de liaison du compte Google (export Drive uniquement, pas de connexion au site)."""
import logging

import requests
from django.contrib import messages
from django.core.exceptions import PermissionDenied
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import get_object_or_404, redirect
from django.views.decorators.http import require_POST

from .. import google_account
from ..drive_export import drive_export_enabled, folder_id_from_url
from ..models import Album, DriveFolder, GoogleAccount
from .converter import albums_for, approved_user_required

logger = logging.getLogger(__name__)

SESSION_STATE = 'google_oauth_state'
SESSION_VERIFIER = 'google_oauth_code_verifier'


def _require_enabled():
    if not google_account.google_link_enabled():
        raise Http404("Export Google Drive non configuré")


def _require_allowed(request):
    if not google_account.google_allowed(request.user):
        raise PermissionDenied("Export Google Drive non autorisé pour ce compte")


@approved_user_required
def connect(request):
    _require_enabled()
    _require_allowed(request)
    flow = google_account.build_flow()
    # offline + consent : Google renvoie un refresh token à chaque liaison
    authorization_url, state = flow.authorization_url(access_type='offline', prompt='consent')
    request.session[SESSION_STATE] = state
    request.session[SESSION_VERIFIER] = flow.code_verifier
    return redirect(authorization_url)


@approved_user_required
def callback(request):
    _require_enabled()
    _require_allowed(request)
    expected_state = request.session.pop(SESSION_STATE, None)
    code_verifier = request.session.pop(SESSION_VERIFIER, None)
    if not expected_state or request.GET.get('state') != expected_state:
        return HttpResponseBadRequest("Paramètre state invalide.")

    if request.GET.get('error') or not request.GET.get('code'):
        messages.info(request, 'Liaison Google annulée.')
        return redirect('index')

    flow = google_account.build_flow(state=expected_state, code_verifier=code_verifier)
    try:
        flow.fetch_token(code=request.GET['code'])
    except Exception as error:
        logger.warning("Échec de l'échange du code OAuth Google : %s", type(error).__name__)
        messages.error(request, 'La liaison avec Google a échoué. Réessayez.')
        return redirect('index')

    credentials = flow.credentials
    if not credentials.refresh_token:
        messages.error(request, 'Google n\'a pas fourni d\'autorisation durable. Réessayez la liaison.')
        return redirect('index')

    email = google_account.email_from_id_token(credentials.id_token)
    GoogleAccount.objects.update_or_create(
        user=request.user,
        defaults={
            'google_email': email,
            'refresh_token_encrypted': google_account.encrypt_token(credentials.refresh_token),
        },
    )
    messages.success(request, f'Compte Google {email} lié.')
    return redirect('index')


@require_POST
@approved_user_required
def disconnect(request):
    account = GoogleAccount.objects.filter(user=request.user).first()
    if account is None:
        return redirect('index')

    try:
        token = google_account.decrypt_token(account.refresh_token_encrypted)
        response = requests.post(google_account.REVOKE_URL, data={'token': token}, timeout=10)
        revoked = response.status_code == 200
    except Exception as error:
        logger.warning("Révocation du token Google impossible : %s", type(error).__name__)
        revoked = False

    account.delete()
    if revoked:
        messages.success(request, 'Compte Google déconnecté.')
    else:
        messages.info(request, 'Compte Google déconnecté ici. Pour retirer aussi l\'accès côté Google : '
                               'myaccount.google.com/connections.')
    return redirect('index')


@require_POST
@approved_user_required
def export(request):
    """Met un album converti dans la file d'export Drive.

    Si le dossier de l'année n'est pas encore connu, l'utilisateur doit dire s'il faut le créer
    ou donner l'URL du dossier existant : l'application ne peut pas le voir (scope drive.file).
    """
    if not drive_export_enabled():
        raise Http404("Export Google Drive non configuré")
    _require_allowed(request)
    album = get_object_or_404(albums_for(request.user), id=request.POST.get('album_id'), owner=request.user)

    if not GoogleAccount.objects.filter(user=request.user).exists():
        messages.error(request, 'Connectez d\'abord votre compte Google.')
        return redirect('index')
    if album.conversion_status != 'completed' or not album.session_date:
        messages.error(request, 'Seul un album converti, avec une date de séance, peut être exporté.')
        return redirect('index')
    if album.export_status in ('queued', 'exporting', 'completed'):
        messages.info(request, f'L\'album "{album.name}" est déjà exporté ou en cours d\'export.')
        return redirect('index')

    year = album.session_year
    create_year = False
    if not DriveFolder.objects.filter(path=year).exists():
        choice = request.POST.get('year_choice')
        if choice == 'create':
            create_year = True
        elif choice == 'existing':
            folder_id = folder_id_from_url(request.POST.get('year_url'))
            if folder_id is None:
                messages.error(request, 'Collez l\'URL d\'un dossier Google Drive '
                                        '(https://drive.google.com/drive/folders/…).')
                return redirect('index')
            DriveFolder.objects.get_or_create(path=year, defaults={'drive_id': folder_id, 'created_by': request.user})
        else:
            messages.error(request, f'Indiquez si le dossier {year} existe déjà dans le Drive de la troupe.')
            return redirect('index')

    Album.objects.filter(id=album.id).update(
        export_status='queued', export_progress=0, export_error='', export_create_year=create_year)
    messages.success(request, f'Export de "{album.name}" vers Google Drive ajouté à la file.')
    return redirect('index')
