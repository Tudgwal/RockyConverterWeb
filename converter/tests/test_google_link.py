"""Liaison du compte Google (change add-google-drive-export, groupes 3 et 4)."""
from unittest import mock

from cryptography.fernet import Fernet
from django.contrib.messages import get_messages
from django.db import connection
from django.test import override_settings
from django.urls import reverse

from converter import google_account
from converter.models import GoogleAccount
from converter.views import google_link

from .helpers import MediaTestCase

TEST_KEY = Fernet.generate_key().decode()
GOOGLE_SETTINGS = {
    "GOOGLE_OAUTH_CLIENT_ID": "client-id.apps.googleusercontent.com",
    "GOOGLE_OAUTH_CLIENT_SECRET": "client-secret",
    "GOOGLE_OAUTH_REDIRECT_URI": "http://testserver/google/callback/",
    "GOOGLE_TOKEN_ENCRYPTION_KEY": TEST_KEY,
}
REFRESH_TOKEN = "1//refresh-token-en-clair"


def fake_id_token(email):
    """id_token non signé : seul le contenu est lu (voir email_from_id_token)."""
    import base64
    import json

    def part(data):
        return base64.urlsafe_b64encode(json.dumps(data).encode()).rstrip(b"=").decode()

    return f"{part({'alg': 'RS256', 'typ': 'JWT'})}.{part({'email': email})}.c2ln"


def fake_flow(refresh_token=REFRESH_TOKEN, email="membre@example.com", fetch_error=None):
    flow = mock.Mock()
    flow.code_verifier = "verifier-123"
    flow.authorization_url.return_value = ("https://accounts.google.com/o/oauth2/auth?fake=1", "state-abc")
    if fetch_error:
        flow.fetch_token.side_effect = fetch_error
    flow.credentials.refresh_token = refresh_token
    flow.credentials.id_token = fake_id_token(email)
    return flow


def messages_of(response):
    return [str(m) for m in get_messages(response.wsgi_request)]


class DisabledTests(MediaTestCase):
    def setUp(self):
        super().setUp()
        self.login(self.create_user())

    def test_buttons_hidden_without_configuration(self):
        response = self.client.get(reverse("index"))
        self.assertFalse(response.context["google_link_enabled"])
        self.assertNotContains(response, "Connecter mon compte Google")

    def test_connect_is_404_without_configuration(self):
        self.assertEqual(self.client.get(reverse("google_connect")).status_code, 404)


@override_settings(**GOOGLE_SETTINGS)
class GoogleLinkTests(MediaTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.create_user(google_allowed=True)
        self.login(self.user)

    def _start(self, flow):
        with mock.patch.object(google_account, "build_flow", return_value=flow):
            return self.client.get(reverse("google_connect"))

    def _callback(self, flow, **params):
        with mock.patch.object(google_account, "build_flow", return_value=flow) as build:
            response = self.client.get(reverse("google_callback"), params, follow=True)
        return response, build

    def test_index_shows_connect_button(self):
        self.assertContains(self.client.get(reverse("index")), "Connecter mon compte Google")

    def test_connect_redirects_to_google_with_offline_consent_and_pkce(self):
        flow = fake_flow()
        response = self._start(flow)

        self.assertRedirects(response, "https://accounts.google.com/o/oauth2/auth?fake=1",
                             fetch_redirect_response=False)
        flow.authorization_url.assert_called_once_with(access_type="offline", prompt="consent")
        session = self.client.session
        self.assertEqual(session[google_link.SESSION_STATE], "state-abc")
        self.assertEqual(session[google_link.SESSION_VERIFIER], "verifier-123")

    def test_real_flow_uses_pkce_and_drive_file_scope_only(self):
        flow = google_account.build_flow()
        url, _state = flow.authorization_url(access_type="offline", prompt="consent")
        self.assertIn("code_challenge=", url)
        self.assertIn("code_challenge_method=S256", url)
        self.assertIn("drive.file", url)
        self.assertNotIn("auth%2Fdrive+", url)
        self.assertNotIn("auth%2Fdrive&", url)

    def test_callback_success_links_account_with_encrypted_token(self):
        flow = fake_flow()
        self._start(flow)
        response, build = self._callback(flow, state="state-abc", code="code-xyz")

        build.assert_called_once_with(state="state-abc", code_verifier="verifier-123")
        flow.fetch_token.assert_called_once_with(code="code-xyz")
        account = GoogleAccount.objects.get(user=self.user)
        self.assertEqual(account.google_email, "membre@example.com")
        self.assertEqual(google_account.decrypt_token(account.refresh_token_encrypted), REFRESH_TOKEN)
        self.assertContains(response, "membre@example.com")
        self.assertContains(response, "Déconnecter Google")

    def test_token_is_not_stored_in_clear(self):
        flow = fake_flow()
        self._start(flow)
        self._callback(flow, state="state-abc", code="code-xyz")

        with connection.cursor() as cursor:
            cursor.execute("SELECT refresh_token_encrypted FROM converter_googleaccount")
            raw = cursor.fetchone()[0]
        self.assertNotIn(REFRESH_TOKEN, raw)

    def test_invalid_state_is_rejected(self):
        flow = fake_flow()
        self._start(flow)
        response, _ = self._callback(flow, state="autre-state", code="code-xyz")

        self.assertEqual(response.status_code, 400)
        flow.fetch_token.assert_not_called()
        self.assertFalse(GoogleAccount.objects.exists())

    def test_callback_without_started_flow_is_rejected(self):
        response, _ = self._callback(fake_flow(), state="state-abc", code="code-xyz")
        self.assertEqual(response.status_code, 400)

    def test_state_cannot_be_replayed(self):
        flow = fake_flow()
        self._start(flow)
        self._callback(flow, state="state-abc", code="code-xyz")
        response, _ = self._callback(flow, state="state-abc", code="code-xyz")
        self.assertEqual(response.status_code, 400)

    def test_consent_refused(self):
        flow = fake_flow()
        self._start(flow)
        response, _ = self._callback(flow, state="state-abc", error="access_denied")

        flow.fetch_token.assert_not_called()
        self.assertFalse(GoogleAccount.objects.exists())
        self.assertIn("Liaison Google annulée.", messages_of(response))

    def test_token_exchange_failure(self):
        flow = fake_flow(fetch_error=ValueError("invalid_grant"))
        self._start(flow)
        response, _ = self._callback(flow, state="state-abc", code="code-xyz")

        self.assertFalse(GoogleAccount.objects.exists())
        self.assertIn("La liaison avec Google a échoué. Réessayez.", messages_of(response))

    def test_missing_refresh_token(self):
        flow = fake_flow(refresh_token=None)
        self._start(flow)
        response, _ = self._callback(flow, state="state-abc", code="code-xyz")
        self.assertFalse(GoogleAccount.objects.exists())

    def test_relinking_replaces_existing_account(self):
        GoogleAccount.objects.create(user=self.user, google_email="ancien@example.com",
                                     refresh_token_encrypted=google_account.encrypt_token("ancien"))
        flow = fake_flow(refresh_token="nouveau", email="nouveau@example.com")
        self._start(flow)
        self._callback(flow, state="state-abc", code="code-xyz")

        account = GoogleAccount.objects.get(user=self.user)
        self.assertEqual(account.google_email, "nouveau@example.com")
        self.assertEqual(google_account.decrypt_token(account.refresh_token_encrypted), "nouveau")

    def test_disconnect_revokes_and_deletes(self):
        GoogleAccount.objects.create(user=self.user, google_email="membre@example.com",
                                     refresh_token_encrypted=google_account.encrypt_token(REFRESH_TOKEN))
        with mock.patch.object(google_link.requests, "post", return_value=mock.Mock(status_code=200)) as post:
            response = self.client.post(reverse("google_disconnect"), follow=True)

        post.assert_called_once_with(google_account.REVOKE_URL, data={"token": REFRESH_TOKEN}, timeout=10)
        self.assertFalse(GoogleAccount.objects.exists())
        self.assertIn("Compte Google déconnecté.", messages_of(response))
        self.assertContains(response, "Connecter mon compte Google")

    def test_disconnect_deletes_even_if_revoke_fails(self):
        GoogleAccount.objects.create(user=self.user, google_email="membre@example.com",
                                     refresh_token_encrypted=google_account.encrypt_token(REFRESH_TOKEN))
        with mock.patch.object(google_link.requests, "post", side_effect=OSError("réseau")):
            self.client.post(reverse("google_disconnect"))
        self.assertFalse(GoogleAccount.objects.exists())

    def test_disconnect_requires_post(self):
        self.assertEqual(self.client.get(reverse("google_disconnect")).status_code, 405)

    def test_unapproved_user_cannot_connect(self):
        self.login(self.create_user("bob", approved=False))
        response = self._start(fake_flow())
        self.assertRedirects(response, reverse("login"), fetch_redirect_response=False)

    def test_user_without_google_permission_cannot_link(self):
        self.login(self.create_user("bob"))
        response = self.client.get(reverse("index"))
        self.assertNotContains(response, "Connecter mon compte Google")
        self.assertContains(response, "demandez l'accès à un administrateur")
        self.assertEqual(self._start(fake_flow()).status_code, 403)
        self.assertEqual(self.client.get(reverse("google_callback"), {"state": "s", "code": "c"}).status_code, 403)

    def test_disconnect_still_works_after_permission_removed(self):
        GoogleAccount.objects.create(user=self.user, google_email="membre@example.com",
                                     refresh_token_encrypted=google_account.encrypt_token(REFRESH_TOKEN))
        self.user.userprofile.google_allowed = False
        self.user.userprofile.save()
        self.assertContains(self.client.get(reverse("index")), "Déconnecter Google")
        with mock.patch.object(google_link.requests, "post", return_value=mock.Mock(status_code=200)):
            self.client.post(reverse("google_disconnect"))
        self.assertFalse(GoogleAccount.objects.filter(user=self.user).exists())

    def test_email_from_id_token(self):
        self.assertEqual(google_account.email_from_id_token(fake_id_token("a@b.fr")), "a@b.fr")
        self.assertEqual(google_account.email_from_id_token(None), "")
