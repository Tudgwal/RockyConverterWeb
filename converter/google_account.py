"""Comptes Google de la troupe pour l'export Drive : configuration, flux OAuth, chiffrement du token."""
import logging
import os

import requests
from cryptography.fernet import Fernet
from django.conf import settings
from google.auth import jwt
from google_auth_oauthlib.flow import Flow

SCOPES = [
    'openid',
    'https://www.googleapis.com/auth/userinfo.email',
    'https://www.googleapis.com/auth/drive.file',
]
REVOKE_URL = 'https://oauth2.googleapis.com/revoke'

logger = logging.getLogger(__name__)

# Google renvoie les scopes sous une autre forme ('email' → 'userinfo.email', ordre différent) :
# sans cette option, oauthlib lève une erreur « Scope has changed » au retour.
os.environ.setdefault('OAUTHLIB_RELAX_TOKEN_SCOPE', '1')


def google_link_enabled():
    """La liaison Google est proposée seulement si toute sa configuration est présente."""
    return all([
        settings.GOOGLE_OAUTH_CLIENT_ID,
        settings.GOOGLE_OAUTH_CLIENT_SECRET,
        settings.GOOGLE_OAUTH_REDIRECT_URI,
        settings.GOOGLE_TOKEN_ENCRYPTION_KEY,
    ])


def _fernet():
    return Fernet(settings.GOOGLE_TOKEN_ENCRYPTION_KEY.encode())


def encrypt_token(token):
    return _fernet().encrypt(token.encode()).decode()


def decrypt_token(encrypted):
    return _fernet().decrypt(encrypted.encode()).decode()


def build_flow(state=None, code_verifier=None):
    """Flux OAuth « Application Web » avec PKCE (code_verifier généré si absent)."""
    client_config = {
        'web': {
            'client_id': settings.GOOGLE_OAUTH_CLIENT_ID,
            'client_secret': settings.GOOGLE_OAUTH_CLIENT_SECRET,
            'auth_uri': 'https://accounts.google.com/o/oauth2/auth',
            'token_uri': 'https://oauth2.googleapis.com/token',
            'redirect_uris': [settings.GOOGLE_OAUTH_REDIRECT_URI],
        }
    }
    return Flow.from_client_config(
        client_config,
        scopes=SCOPES,
        redirect_uri=settings.GOOGLE_OAUTH_REDIRECT_URI,
        state=state,
        code_verifier=code_verifier,
    )


def email_from_id_token(id_token):
    """Adresse du compte Google. L'id_token vient directement du endpoint token de Google (TLS) :
    sa signature n'a pas besoin d'être revérifiée (OpenID Connect Core, section 3.1.3.7)."""
    if not id_token:
        return ''
    claims = jwt.decode(id_token, verify=False)
    return claims.get('email', '')


def revoke(account):
    """Tente de révoquer le token d'un compte auprès de Google. Retourne True si Google a confirmé."""
    try:
        token = decrypt_token(account.refresh_token_encrypted)
        return requests.post(REVOKE_URL, data={'token': token}, timeout=10).status_code == 200
    except Exception as error:
        logger.warning("Révocation du token Google impossible : %s", type(error).__name__)
        return False


def google_allowed(user):
    """Vrai si un administrateur a autorisé cet utilisateur à lier Google et exporter vers Drive."""
    from .models import UserProfile
    return UserProfile.objects.filter(user=user, approved=True, google_allowed=True).exists()
