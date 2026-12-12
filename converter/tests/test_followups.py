"""Tests du change fix-deletion-and-upload-feedback."""
import os

from django.contrib.messages import get_messages
from django.urls import reverse

from converter import jobs
from converter.models import Album

from .helpers import MediaTestCase, make_upload, make_zip_upload

XHR = {"HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}


class DeletedDuringConversionTests(MediaTestCase):
    def setUp(self):
        super().setUp()
        self.login(self.create_user())

    def _queued_album(self, name, count=3):
        self.client.post(reverse("upload"), {
            "session_date": "2026-02-14", "photos": [make_upload(f"{name}_{i}.jpg") for i in range(count)]})
        album = Album.objects.latest("id")
        self.client.post(reverse("convert"), {"album_id": album.id})
        return album

    def test_worker_skips_album_deleted_mid_conversion_and_continues(self):
        doomed = self._queued_album("supprime")
        survivor = self._queued_album("suivant")
        original = jobs._update_album
        calls = {"n": 0}

        def delete_on_first_progress(album, **fields):
            if album.id == doomed.id and calls["n"] == 0:
                calls["n"] += 1
                Album.objects.filter(id=doomed.id).delete()
            return original(album, **fields)

        jobs._update_album = delete_on_first_progress
        self.addCleanup(setattr, jobs, "_update_album", original)

        processed = jobs.run_pending_jobs()

        self.assertEqual(processed, 2)
        self.assertFalse(os.path.exists(f"{doomed.old_path}_resized"))
        survivor.refresh_from_db()
        self.assertEqual(survivor.conversion_status, "completed")

    def test_delete_refused_while_converting(self):
        album = self._queued_album("encours")
        Album.objects.filter(id=album.id).update(conversion_status="converting")

        response = self.client.post(reverse("delete"), {"album_id": album.id}, follow=True)

        self.assertTrue(Album.objects.filter(id=album.id).exists())
        self.assertTrue(os.path.exists(album.old_path))
        self.assertContains(response, "attendez la fin")

    def test_delete_allowed_while_queued_and_worker_skips_it(self):
        album = self._queued_album("enfile")

        self.client.post(reverse("delete"), {"album_id": album.id})

        self.assertFalse(Album.objects.filter(id=album.id).exists())
        self.assertIsNone(jobs.claim_next_album())


class UploadFeedbackTests(MediaTestCase):
    def setUp(self):
        super().setUp()
        self.login(self.create_user())

    def test_xhr_success_returns_redirect_and_message_shows_on_index(self):
        response = self.client.post(reverse("upload"), {
            "session_date": "2026-02-14", "photos": [make_upload("a.jpg")]}, **XHR)

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response.json(), {"success": True, "redirect": reverse("index")})
        index = self.client.get(reverse("index"))
        self.assertContains(index, "créé avec succès")

    def test_xhr_upload_without_valid_image_returns_errors(self):
        archive = make_zip_upload("vide.zip", {"notes.txt": b"rien"})

        response = self.client.post(reverse("upload"), {"session_date": "2026-02-14", "compressed_file": archive}, **XHR)

        self.assertEqual(response.status_code, 400)
        self.assertEqual(response.json(), {"success": False, "errors": ["Aucun fichier valide n'a été uploadé."]})
        self.assertFalse(Album.objects.exists())
        # Aucun message en attente : rien ne s'affichera à tort sur la page suivante
        self.assertEqual(list(get_messages(response.wsgi_request)), [])

    def test_xhr_form_without_files_returns_form_error(self):
        response = self.client.post(reverse("upload"), {"session_date": "2026-02-14"}, **XHR)

        self.assertEqual(response.status_code, 400)
        self.assertIn("Veuillez sélectionner", response.json()["errors"][0])

    def test_classic_post_failure_renders_upload_page_with_error(self):
        archive = make_zip_upload("vide.zip", {"notes.txt": b"rien"})

        response = self.client.post(reverse("upload"), {"session_date": "2026-02-14", "compressed_file": archive})

        self.assertEqual(response.status_code, 200)
        self.assertTemplateUsed(response, "converter/upload.html")
        messages = [str(m) for m in get_messages(response.wsgi_request)]
        self.assertEqual(messages, ["Aucun fichier valide n'a été uploadé."])
