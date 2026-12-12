"""Comptes Google de la troupe (changes add-google-drive-export et shared-google-accounts)."""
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
        self.login(self.create_user(is_staff=True, is_superuser=True))

    def test_connect_is_404_without_configuration(self):
        self.assertEqual(self.client.get(reverse("google_connect")).status_code, 404)


def make_account(email, primary=False, token=REFRESH_TOKEN):
    return GoogleAccount.objects.create(google_email=email, is_primary=primary,
                                        refresh_token_encrypted=google_account.encrypt_token(token))


@override_settings(**GOOGLE_SETTINGS)
class TroupeAccountLinkTests(MediaTestCase):
    """Comptes Google de la troupe, reliés par le staff (change shared-google-accounts)."""

    def setUp(self):
        super().setUp()
        self.admin = self.create_user("admin", is_staff=True, is_superuser=True)
        self.login(self.admin)

    def _start(self, flow):
        with mock.patch.object(google_account, "build_flow", return_value=flow):
            return self.client.get(reverse("google_connect"))

    def _callback(self, flow, **params):
        with mock.patch.object(google_account, "build_flow", return_value=flow) as build:
            response = self.client.get(reverse("google_callback"), params, follow=True)
        return response, build

    def test_admin_list_offers_link_button(self):
        response = self.client.get(reverse("admin:converter_googleaccount_changelist"))
        self.assertContains(response, "Relier un compte Google")
        self.assertContains(response, reverse("google_connect"))

    def test_connect_redirects_to_google_with_offline_consent_and_pkce(self):
        flow = fake_flow()
        response = self._start(flow)

        self.assertRedirects(response, "https://accounts.google.com/o/oauth2/auth?fake=1",
                             fetch_redirect_response=False)
        flow.authorization_url.assert_called_once_with(access_type="offline", prompt="consent select_account")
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

    def test_first_account_is_linked_as_primary(self):
        flow = fake_flow(email="troupe@example.com")
        self._start(flow)
        response, build = self._callback(flow, state="state-abc", code="code-xyz")

        build.assert_called_once_with(state="state-abc", code_verifier="verifier-123")
        flow.fetch_token.assert_called_once_with(code="code-xyz")
        account = GoogleAccount.objects.get()
        self.assertEqual(account.google_email, "troupe@example.com")
        self.assertTrue(account.is_primary)
        self.assertEqual(google_account.decrypt_token(account.refresh_token_encrypted), REFRESH_TOKEN)
        self.assertEqual(response.request["PATH_INFO"], reverse("admin:converter_googleaccount_changelist"))
        self.assertIn("Compte Google troupe@example.com relié.", messages_of(response))

    def test_second_account_is_not_primary(self):
        make_account("a@example.com", primary=True)
        flow = fake_flow(email="b@example.com")
        self._start(flow)
        self._callback(flow, state="state-abc", code="code-xyz")
        self.assertEqual(list(GoogleAccount.objects.values_list("google_email", "is_primary")),
                         [("a@example.com", True), ("b@example.com", False)])

    def test_relinking_same_address_replaces_token(self):
        make_account("a@example.com", primary=True, token="ancien")
        flow = fake_flow(refresh_token="nouveau", email="a@example.com")
        self._start(flow)
        self._callback(flow, state="state-abc", code="code-xyz")
        account = GoogleAccount.objects.get()
        self.assertEqual(google_account.decrypt_token(account.refresh_token_encrypted), "nouveau")
        self.assertTrue(account.is_primary)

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
        self._callback(flow, state="state-abc", code="code-xyz")
        self.assertFalse(GoogleAccount.objects.exists())

    def test_non_staff_cannot_link(self):
        self.login(self.create_user("bob", google_allowed=True))
        response = self._start(fake_flow())
        self.assertEqual(response.status_code, 302)
        self.assertIn(reverse("admin:login"), response["Location"])
        self.assertIn(reverse("admin:login"),
                      self.client.get(reverse("google_callback"), {"state": "s", "code": "c"})["Location"])
        self.assertFalse(GoogleAccount.objects.exists())

    def test_make_primary_action(self):
        a = make_account("a@example.com", primary=True)
        b = make_account("b@example.com")
        self.client.post(reverse("admin:converter_googleaccount_changelist"),
                         {"action": "make_primary", "_selected_action": [b.id]})
        a.refresh_from_db()
        b.refresh_from_db()
        self.assertFalse(a.is_primary)
        self.assertTrue(b.is_primary)

    def test_delete_in_admin_revokes_and_passes_priority(self):
        a = make_account("a@example.com", primary=True)
        b = make_account("b@example.com")
        with mock.patch.object(google_account.requests, "post", return_value=mock.Mock(status_code=200)) as post:
            self.client.post(reverse("admin:converter_googleaccount_delete", args=[a.id]), {"post": "yes"})

        post.assert_called_once_with(google_account.REVOKE_URL, data={"token": REFRESH_TOKEN}, timeout=10)
        self.assertEqual(list(GoogleAccount.objects.all()), [b])
        b.refresh_from_db()
        self.assertTrue(b.is_primary)

    def test_delete_even_if_revoke_fails(self):
        a = make_account("a@example.com", primary=True)
        with mock.patch.object(google_account.requests, "post", side_effect=OSError("réseau")):
            self.client.post(reverse("admin:converter_googleaccount_delete", args=[a.id]), {"post": "yes"})
        self.assertFalse(GoogleAccount.objects.exists())

    def test_admin_cannot_add_account_by_hand(self):
        self.assertEqual(self.client.get(reverse("admin:converter_googleaccount_add")).status_code, 403)

    def test_member_index_has_no_personal_link(self):
        self.login(self.create_user("bob", google_allowed=True))
        response = self.client.get(reverse("index"))
        self.assertNotContains(response, "Connecter mon compte Google")
        self.assertContains(response, "aucun compte Google de la troupe relié")

    def test_member_without_permission_sees_hint(self):
        make_account("a@example.com", primary=True)
        self.login(self.create_user("bob"))
        self.assertContains(self.client.get(reverse("index")), "demandez l'accès à un administrateur")

    def test_email_from_id_token(self):
        self.assertEqual(google_account.email_from_id_token(fake_id_token("a@b.fr")), "a@b.fr")
        self.assertEqual(google_account.email_from_id_token(None), "")
