"""Vues de liaison du compte Google (export Drive uniquement, pas de connexion au site)."""
import logging

import requests
from django.contrib import messages
from django.http import Http404, HttpResponseBadRequest
from django.shortcuts import redirect
from django.views.decorators.http import require_POST

from .. import google_account
from ..models import GoogleAccount
from .converter import approved_user_required

logger = logging.getLogger(__name__)

SESSION_STATE = 'google_oauth_state'
SESSION_VERIFIER = 'google_oauth_code_verifier'


def _require_enabled():
    if not google_account.google_link_enabled():
        raise Http404("Export Google Drive non configuré")


@approved_user_required
def connect(request):
    _require_enabled()
    flow = google_account.build_flow()
    # offline + consent : Google renvoie un refresh token à chaque liaison
    authorization_url, state = flow.authorization_url(access_type='offline', prompt='consent')
    request.session[SESSION_STATE] = state
    request.session[SESSION_VERIFIER] = flow.code_verifier
    return redirect(authorization_url)


@approved_user_required
def callback(request):
    _require_enabled()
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
