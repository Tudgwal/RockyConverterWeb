"""Export Google Drive (change add-google-drive-export, groupe 5)."""
import itertools
import json
from unittest import mock

import httplib2
from cryptography.fernet import Fernet
from django.contrib.messages import get_messages
from django.test import override_settings
from django.urls import reverse
from google.auth.exceptions import RefreshError
from googleapiclient.errors import HttpError

from converter import drive_export, google_account
from converter.jobs import run_pending_jobs
from converter.models import Album, DriveFolder, GoogleAccount

from .helpers import MediaTestCase, make_upload

COMMON_FOLDER = "COMMON_FOLDER_ID"
SETTINGS = {
    "GOOGLE_OAUTH_CLIENT_ID": "client-id.apps.googleusercontent.com",
    "GOOGLE_OAUTH_CLIENT_SECRET": "client-secret",
    "GOOGLE_OAUTH_REDIRECT_URI": "http://testserver/google/callback/",
    "GOOGLE_TOKEN_ENCRYPTION_KEY": Fernet.generate_key().decode(),
    "GOOGLE_DRIVE_EXPORT_FOLDER_ID": COMMON_FOLDER,
}


def http_error(status, reason="notFound"):
    content = json.dumps({"error": {"message": reason, "errors": [{"reason": reason}]}}).encode()
    return HttpError(httplib2.Response({"status": status}), content)


class FakeDrive:
    """Drive simulé : dossiers et fichiers en mémoire, pannes configurables."""

    def __init__(self):
        self.ids = (f"ID{n}" for n in itertools.count(1))
        self.folders = {COMMON_FOLDER: ("Générale", None)}
        self.files = []
        self.uploaded_by = []    # adresse du compte de chaque fichier envoyé
        self.missing = set()    # ID de dossiers supprimés à la main : 404
        self.forbidden = set()   # ID de dossiers sans accès : 403
        self.upload_error = None
        self.refresh_error = False
        self.full = set()        # adresses des comptes dont le Drive est plein
        self.account = None

    def __call__(self, account):
        if self.refresh_error:
            raise RefreshError("invalid_grant: Token has been expired or revoked.")
        self.account = account
        return self

    def _check_parent(self, parent_id):
        if parent_id in self.forbidden:
            raise http_error(403, "forbidden")
        # Un dossier supprimé emporte ses sous-dossiers
        folder_id = parent_id
        while folder_id is not None:
            if folder_id in self.missing or folder_id not in self.folders:
                raise http_error(404)
            folder_id = self.folders[folder_id][1]

    def create_folder(self, name, parent_id):
        self._check_parent(parent_id)
        folder_id = next(self.ids)
        self.folders[folder_id] = (name, parent_id)
        return folder_id

    def upload(self, path, parent_id):
        if self.upload_error:
            raise self.upload_error
        if self.account.google_email in self.full:
            raise http_error(403, "storageQuotaExceeded")
        self._check_parent(parent_id)
        self.files.append((path.rsplit("/", 1)[-1], parent_id))
        self.uploaded_by.append(self.account.google_email)
        return next(self.ids)

    def children(self, parent_id):
        return [name for name, parent in self.folders.values() if parent == parent_id]

    def child(self, parent_id, name):
        matches = [fid for fid, (n, parent) in self.folders.items() if parent == parent_id and n == name]
        assert len(matches) == 1, (name, matches)
        return matches[0]


@override_settings(**SETTINGS)
class DriveExportTestCase(MediaTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.create_user(google_allowed=True)
        self.login(self.user)
        self.account = self.add_account("troupe-a@example.com", primary=True)
        self.drive = FakeDrive()
        patcher = mock.patch.object(drive_export, "DriveClient", self.drive)
        patcher.start()
        self.addCleanup(patcher.stop)

    def add_account(self, email, primary=False):
        return GoogleAccount.objects.create(google_email=email, is_primary=primary,
                                            refresh_token_encrypted=google_account.encrypt_token("refresh"))

    def converted_album(self, date="2026-02-14", count=2):
        self.client.post(reverse("upload"), {
            "session_date": date, "photos": [make_upload(f"p{i}.jpg") for i in range(count)]})
        album = Album.objects.latest("id")
        self.client.post(reverse("convert"), {"album_id": album.id})
        run_pending_jobs()
        album.refresh_from_db()
        self.assertEqual(album.conversion_status, "completed")
        return album

    def queue_export(self, album, create_year=False, account=None):
        Album.objects.filter(id=album.id).update(export_status="queued", export_create_year=create_year,
                                                 export_account=account or self.account)

    def export(self, album, create_year=False, account=None):
        self.queue_export(album, create_year, account)
        run_pending_jobs()
        album.refresh_from_db()
        return album

    def known_year(self, year="2026", drive_id=None):
        drive_id = drive_id or self.drive.create_folder(year, COMMON_FOLDER)
        DriveFolder.objects.create(path=year, drive_id=drive_id)
        return drive_id


class WorkerExportTests(DriveExportTestCase):
    def test_export_into_known_year_creates_session_folder_and_uploads_all(self):
        year_id = self.known_year()
        album = self.export(self.converted_album())

        self.assertEqual(album.export_status, "completed", album.export_error)
        self.assertEqual(album.export_progress, 100)
        session = DriveFolder.objects.get(path="2026/2026-02-14")
        self.assertEqual(self.drive.folders[session.drive_id], ("2026-02-14", year_id))
        photos = DriveFolder.objects.get(path="2026/2026-02-14/Photos converties").drive_id
        self.assertEqual(sorted(self.drive.files), [("p0.jpg", photos), ("p1.jpg", photos)])
        self.assertEqual(album.export_folder_url, f"https://drive.google.com/drive/folders/{session.drive_id}")

    def test_session_tree(self):
        self.known_year()
        self.export(self.converted_album())

        session_id = DriveFolder.objects.get(path="2026/2026-02-14").drive_id
        self.assertEqual(sorted(self.drive.children(session_id)), ["Exclues", "Photos converties", "Selection", "Toutes les photos"])
        selection = self.drive.child(session_id, "Selection")
        self.assertEqual(sorted(self.drive.children(selection)), ["Facebook", "Insta"])
        self.assertEqual(DriveFolder.objects.get(path="2026/2026-02-14/Selection/Insta").drive_id,
                         self.drive.child(selection, "Insta"))

    def test_session_folder_without_tree_gets_it(self):
        year_id = self.known_year()
        session_id = self.drive.create_folder("2026-02-14", year_id)
        DriveFolder.objects.create(path="2026/2026-02-14", drive_id=session_id)

        album = self.export(self.converted_album())

        self.assertEqual(album.export_status, "completed", album.export_error)
        self.assertEqual(self.drive.children(year_id), ["2026-02-14"])
        photos = self.drive.child(session_id, "Photos converties")
        self.assertEqual({parent for _name, parent in self.drive.files}, {photos})

    def test_session_with_previous_tree_gets_converted_folder(self):
        # Séance exportée avant l'ajout de « Photos converties » : seul ce dossier est créé
        year_id = self.known_year()
        session_id = self.drive.create_folder("2026-02-14", year_id)
        DriveFolder.objects.create(path="2026/2026-02-14", drive_id=session_id)
        selection = self.drive.create_folder("Selection", session_id)
        for relative, parent in [("Toutes les photos", session_id), ("Exclues", session_id),
                                 ("Selection/Insta", selection), ("Selection/Facebook", selection)]:
            folder_id = self.drive.create_folder(relative.rpartition("/")[2], parent)
            DriveFolder.objects.create(path=f"2026/2026-02-14/{relative}", drive_id=folder_id)
        DriveFolder.objects.create(path="2026/2026-02-14/Selection", drive_id=selection)

        album = self.export(self.converted_album())

        self.assertEqual(album.export_status, "completed", album.export_error)
        self.assertEqual(sorted(self.drive.children(session_id)),
                         ["Exclues", "Photos converties", "Selection", "Toutes les photos"])
        photos = self.drive.child(session_id, "Photos converties")
        self.assertEqual({parent for _name, parent in self.drive.files}, {photos})

    def test_photos_folder_deleted_by_hand_is_recreated_in_same_session(self):
        self.known_year()
        self.export(self.converted_album())
        session_id = DriveFolder.objects.get(path="2026/2026-02-14").drive_id
        old_photos = DriveFolder.objects.get(path="2026/2026-02-14/Photos converties").drive_id
        self.drive.missing.add(old_photos)

        album = self.export(self.converted_album())

        self.assertEqual(album.export_status, "completed", album.export_error)
        self.assertEqual(DriveFolder.objects.get(path="2026/2026-02-14").drive_id, session_id)
        new_photos = DriveFolder.objects.get(path="2026/2026-02-14/Photos converties").drive_id
        self.assertNotEqual(new_photos, old_photos)
        self.assertEqual(self.drive.folders[new_photos], ("Photos converties", session_id))
        self.assertEqual(self.drive.children(session_id).count("Selection"), 1)

    def test_export_refused_when_permission_removed(self):
        self.known_year()
        album = self.converted_album()
        self.queue_export(album)
        self.user.userprofile.google_allowed = False
        self.user.userprofile.save()
        run_pending_jobs()
        album.refresh_from_db()
        self.assertEqual(album.export_status, "error")
        self.assertEqual(album.export_error, drive_export.NOT_ALLOWED_MESSAGE)
        self.assertEqual(self.drive.files, [])

    def test_unknown_year_is_created_when_user_chose_create(self):
        album = self.export(self.converted_album(), create_year=True)

        self.assertEqual(album.export_status, "completed", album.export_error)
        year = DriveFolder.objects.get(path="2026")
        self.assertEqual(self.drive.folders[year.drive_id], ("2026", COMMON_FOLDER))
        self.assertEqual(year.created_by, self.user)

    def test_unknown_year_without_choice_fails(self):
        album = self.export(self.converted_album())
        self.assertEqual(album.export_status, "error")
        self.assertIn("Dossier 2026 inconnu", album.export_error)
        self.assertEqual(self.drive.files, [])

    def test_second_member_reuses_same_session_folder(self):
        self.known_year()
        first = self.export(self.converted_album())
        bob = self.create_user("bob", google_allowed=True)
        self.login(bob)
        second = self.export(self.converted_album())

        self.assertEqual(second.export_status, "completed", second.export_error)
        self.assertEqual(first.export_folder_url, second.export_folder_url)
        self.assertEqual(DriveFolder.objects.filter(path="2026/2026-02-14").count(), 1)
        self.assertEqual(self.drive.children(DriveFolder.objects.get(path="2026").drive_id), ["2026-02-14"])
        self.assertEqual(len(self.drive.files), 4)

    def test_session_folder_deleted_by_hand_is_recreated(self):
        self.known_year()
        first = self.export(self.converted_album())
        old_id = DriveFolder.objects.get(path="2026/2026-02-14").drive_id
        self.drive.missing.add(old_id)

        second = self.export(self.converted_album())

        new_id = DriveFolder.objects.get(path="2026/2026-02-14").drive_id
        self.assertEqual(second.export_status, "completed", second.export_error)
        self.assertNotEqual(new_id, old_id)
        self.assertTrue(second.export_folder_url.endswith(new_id))
        self.assertNotEqual(first.export_folder_url, second.export_folder_url)

    def test_missing_year_folder_is_forgotten(self):
        year_id = self.known_year()
        self.drive.missing.add(year_id)

        album = self.export(self.converted_album())

        self.assertEqual(album.export_status, "error")
        self.assertIn("Dossier 2026 introuvable", album.export_error)
        self.assertFalse(DriveFolder.objects.filter(path="2026").exists())

    def test_no_access_to_common_folder(self):
        self.drive.forbidden.add(COMMON_FOLDER)
        album = self.export(self.converted_album(), create_year=True)
        self.assertEqual(album.export_error, drive_export.NO_ACCESS_MESSAGE)

    def test_quota_exceeded_with_single_account(self):
        self.known_year()
        self.drive.full.add("troupe-a@example.com")
        album = self.export(self.converted_album())
        self.assertEqual(album.export_status, "error")
        self.assertEqual(album.export_error, drive_export.QUOTA_MESSAGE)

    def test_full_drive_falls_back_to_other_account(self):
        self.known_year()
        other = self.add_account("troupe-b@example.com")
        self.drive.full.add("troupe-a@example.com")

        album = self.export(self.converted_album(count=3))

        self.assertEqual(album.export_status, "completed", album.export_error)
        self.assertEqual(self.drive.uploaded_by, ["troupe-b@example.com"] * 3)
        photos = DriveFolder.objects.get(path="2026/2026-02-14/Photos converties").drive_id
        self.assertEqual({parent for _name, parent in self.drive.files}, {photos})
        self.assertEqual(album.export_account, other)
        self.assertContains(self.client.get(reverse("index")), "avec troupe-b@example.com")

    def test_fallback_mid_export_keeps_sent_files(self):
        self.known_year()
        self.add_account("troupe-b@example.com")
        real_upload = self.drive.upload

        def fill_after_first(path, parent_id):
            result = real_upload(path, parent_id)
            self.drive.full.add("troupe-a@example.com")
            return result

        self.drive.upload = fill_after_first
        album = self.export(self.converted_album(count=3))

        self.assertEqual(album.export_status, "completed", album.export_error)
        self.assertEqual(self.drive.uploaded_by,
                         ["troupe-a@example.com", "troupe-b@example.com", "troupe-b@example.com"])

    def test_fallback_starts_with_primary(self):
        self.known_year()
        c = self.add_account("troupe-c@example.com")
        self.add_account("troupe-b@example.com")
        self.drive.full.add("troupe-c@example.com")

        album = self.export(self.converted_album(), account=c)

        self.assertEqual(album.export_status, "completed", album.export_error)
        self.assertEqual(set(self.drive.uploaded_by), {"troupe-a@example.com"})

    def test_all_accounts_full(self):
        self.known_year()
        self.add_account("troupe-b@example.com")
        self.drive.full.update({"troupe-a@example.com", "troupe-b@example.com"})
        album = self.export(self.converted_album())
        self.assertEqual(album.export_status, "error")
        self.assertEqual(album.export_error, drive_export.QUOTA_MESSAGE)

    def test_revoked_token_keeps_account(self):
        self.known_year()
        self.drive.refresh_error = True
        album = self.export(self.converted_album())

        self.assertEqual(album.export_error, drive_export.RELINK_MESSAGE.format(email="troupe-a@example.com"))
        self.assertTrue(GoogleAccount.objects.filter(id=self.account.id).exists())

    def test_no_account_left_before_export(self):
        self.known_year()
        album = self.converted_album()
        self.queue_export(album)
        GoogleAccount.objects.all().delete()
        run_pending_jobs()
        album.refresh_from_db()
        self.assertEqual(album.export_error, drive_export.NO_ACCOUNT_MESSAGE)

    def test_deleted_chosen_account_uses_primary(self):
        self.known_year()
        b = self.add_account("troupe-b@example.com")
        album = self.converted_album()
        self.queue_export(album, account=b)
        b.delete()
        run_pending_jobs()
        album.refresh_from_db()
        self.assertEqual(album.export_status, "completed", album.export_error)
        self.assertEqual(set(self.drive.uploaded_by), {"troupe-a@example.com"})

    def test_album_deleted_during_export_stops_quietly(self):
        self.known_year()
        album = self.converted_album(count=3)
        real_upload = self.drive.upload

        def upload_then_delete(path, parent_id):
            Album.objects.filter(id=album.id).delete()
            return real_upload(path, parent_id)

        self.drive.upload = upload_then_delete
        self.queue_export(album)
        self.assertEqual(run_pending_jobs(), 1)
        self.assertEqual(len(self.drive.files), 1)

    def test_interrupted_export_is_recovered(self):
        album = self.converted_album()
        Album.objects.filter(id=album.id).update(export_status="exporting")
        self.assertEqual(drive_export.recover_interrupted_exports(), 1)
        album.refresh_from_db()
        self.assertEqual(album.export_status, "error")
        self.assertEqual(album.export_error, drive_export.INTERRUPTED_MESSAGE)


class ExportViewTests(DriveExportTestCase):
    def post_export(self, album, **data):
        return self.client.post(reverse("google_export"), {"album_id": album.id, **data}, follow=True)

    def messages_of(self, response):
        return [str(m) for m in get_messages(response.wsgi_request)]

    def test_known_year_queues_without_question(self):
        self.known_year()
        album = self.converted_album()
        self.post_export(album)
        album.refresh_from_db()
        self.assertEqual(album.export_status, "queued")
        self.assertFalse(album.export_create_year)

    def test_unknown_year_without_choice_is_refused(self):
        album = self.converted_album()
        response = self.post_export(album)
        album.refresh_from_db()
        self.assertEqual(album.export_status, "none")
        self.assertIn("Indiquez si le dossier 2026 existe déjà dans le Drive de la troupe.", self.messages_of(response))

    def test_unknown_year_create(self):
        album = self.converted_album()
        self.post_export(album, year_choice="create")
        album.refresh_from_db()
        self.assertEqual(album.export_status, "queued")
        self.assertTrue(album.export_create_year)
        self.assertFalse(DriveFolder.objects.exists())

    def test_unknown_year_existing_url_is_recorded(self):
        album = self.converted_album()
        self.post_export(album, year_choice="existing",
                         year_url="https://drive.google.com/drive/folders/1AbCdEfGhIjKlMn?usp=sharing")
        album.refresh_from_db()
        self.assertEqual(album.export_status, "queued")
        year = DriveFolder.objects.get(path="2026")
        self.assertEqual(year.drive_id, "1AbCdEfGhIjKlMn")
        self.assertEqual(year.created_by, self.user)

    def test_unknown_year_invalid_url_is_refused(self):
        album = self.converted_album()
        response = self.post_export(album, year_choice="existing", year_url="https://example.com/folders/1AbCdEfGhIjKlMn")
        album.refresh_from_db()
        self.assertEqual(album.export_status, "none")
        self.assertFalse(DriveFolder.objects.exists())
        # Les messages de l'upload et de la conversion précèdent celui de l'export
        self.assertTrue(any("Collez l'URL d'un dossier Google Drive" in m for m in self.messages_of(response)))

    def test_completed_export_is_not_queued_again(self):
        self.known_year()
        album = self.export(self.converted_album())
        self.post_export(album)
        album.refresh_from_db()
        self.assertEqual(album.export_status, "completed")

    def test_requires_a_troupe_account(self):
        self.known_year()
        album = self.converted_album()
        GoogleAccount.objects.all().delete()
        self.assertNotContains(self.client.get(reverse("index")), "Exporter vers Drive")
        response = self.post_export(album)
        album.refresh_from_db()
        self.assertEqual(album.export_status, "none")
        self.assertIn("Aucun compte Google de la troupe n'est relié : prévenez un administrateur.",
                      self.messages_of(response))

    def test_single_account_is_used_without_choice(self):
        self.known_year()
        album = self.converted_album()
        self.post_export(album)
        album.refresh_from_db()
        self.assertEqual(album.export_account, self.account)

    def test_chosen_account_is_recorded(self):
        self.known_year()
        b = self.add_account("troupe-b@example.com")
        album = self.converted_album()
        self.post_export(album, account_id=b.id)
        album.refresh_from_db()
        self.assertEqual(album.export_status, "queued")
        self.assertEqual(album.export_account, b)

    def test_unknown_account_is_refused(self):
        self.known_year()
        album = self.converted_album()
        response = self.post_export(album, account_id=999)
        album.refresh_from_db()
        self.assertEqual(album.export_status, "none")
        self.assertIn("Compte Google inconnu.", self.messages_of(response))

    def test_index_offers_both_accounts_primary_checked(self):
        self.known_year()
        b = self.add_account("troupe-b@example.com")
        self.converted_album()
        response = self.client.get(reverse("index"))
        self.assertContains(response, 'openExportDialog(this)')
        self.assertContains(response, 'data-year-unknown="false"')
        self.assertContains(response, f'name="account_id" value="{self.account.id}" checked')
        self.assertContains(response, f'name="account_id" value="{b.id}" ')
        self.assertContains(response, "troupe-a@example.com <em>(prioritaire)</em>")

    def test_requires_converted_album_with_date(self):
        self.known_year()
        self.client.post(reverse("upload"), {"session_date": "2026-02-14", "photos": [make_upload("a.jpg")]})
        album = Album.objects.latest("id")
        self.post_export(album)
        album.refresh_from_db()
        self.assertEqual(album.export_status, "none")

    def test_other_users_album_is_404(self):
        self.known_year()
        album = self.converted_album()
        self.login(self.create_user("bob", google_allowed=True))
        response = self.client.post(reverse("google_export"), {"album_id": album.id})
        self.assertEqual(response.status_code, 404)

    def test_export_view_requires_permission(self):
        self.known_year()
        album = self.converted_album()
        self.user.userprofile.google_allowed = False
        self.user.userprofile.save()
        self.assertNotContains(self.client.get(reverse("index")), "Exporter vers Drive")
        response = self.client.post(reverse("google_export"), {"album_id": album.id})
        self.assertEqual(response.status_code, 403)
        album.refresh_from_db()
        self.assertEqual(album.export_status, "none")

    def test_export_progress_is_in_status_column(self):
        self.known_year()
        album = self.converted_album()
        Album.objects.filter(id=album.id).update(export_status="exporting", export_progress=40)
        response = self.client.get(reverse("index"))
        self.assertContains(response, f'id="export-bar-{album.id}"')
        self.assertNotContains(response, "Exporter vers Drive")

    def test_index_asks_year_only_when_unknown(self):
        self.converted_album()
        response = self.client.get(reverse("index"))
        # Année inconnue : le bouton ouvre la fenêtre de question
        self.assertContains(response, 'data-year-unknown="true"')
        self.assertContains(response, 'id="export-dialog"')
        # Année connue et un seul compte : export direct, sans fenêtre
        self.known_year()
        response = self.client.get(reverse("index"))
        self.assertNotContains(response, "openExportDialog(this)")
        self.assertNotContains(response, 'name="account_id"')
        self.assertContains(response, "Exporter vers Drive")

    def test_index_links_to_exported_folder(self):
        self.known_year()
        album = self.export(self.converted_album())
        self.assertContains(self.client.get(reverse("index")), album.export_folder_url)

    def test_delete_refused_while_exporting(self):
        album = self.converted_album()
        Album.objects.filter(id=album.id).update(export_status="exporting")
        self.client.post(reverse("delete"), {"album_id": album.id})
        self.assertTrue(Album.objects.filter(id=album.id).exists())


class FolderUrlTests(MediaTestCase):
    def test_accepted_urls(self):
        for url in [
            "https://drive.google.com/drive/folders/1AbCdEfGhIjKlMn",
            "https://drive.google.com/drive/folders/1AbCdEfGhIjKlMn?usp=sharing",
            "https://drive.google.com/drive/u/0/folders/1AbCdEfGhIjKlMn",
            "https://drive.google.com/drive/u/2/folders/1AbCdEfGhIjKlMn/",
            "https://drive.google.com/open?id=1AbCdEfGhIjKlMn",
            "  https://drive.google.com/drive/folders/1AbCdEfGhIjKlMn  ",
        ]:
            with self.subTest(url=url):
                self.assertEqual(drive_export.folder_id_from_url(url), "1AbCdEfGhIjKlMn")

    def test_rejected_urls(self):
        for url in [
            "",
            None,
            "1AbCdEfGhIjKlMn",
            "https://example.com/drive/folders/1AbCdEfGhIjKlMn",
            "https://drive.google.com.evil.fr/drive/folders/1AbCdEfGhIjKlMn",
            "https://drive.google.com/file/d/1AbCdEfGhIjKlMn/view",
            "https://drive.google.com/drive/folders/",
            "javascript:alert(1)",
        ]:
            with self.subTest(url=url):
                self.assertIsNone(drive_export.folder_id_from_url(url))
