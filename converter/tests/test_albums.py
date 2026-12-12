"""Tests du comportement actuel : upload, conversion, téléchargement, suppression, accès."""
import io
import os
import zipfile

from django.urls import reverse
from PIL import Image

from converter.jobs import run_pending_jobs
from converter.models import Album

from .helpers import (
    MediaTestCase,
    make_image_bytes,
    make_tar_upload,
    make_upload,
    make_zip_upload,
)


class UploadTests(MediaTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.create_user()
        self.login(self.user)

    def test_upload_individual_photos(self):
        response = self.client.post(reverse("upload"), {
            "session_date": "2026-02-14",
            "photos": [make_upload("a.jpg"), make_upload("b.png", fmt="PNG")],
        })

        self.assertRedirects(response, reverse("index"))
        album = Album.objects.get()
        self.assertEqual(album.file_count, 2)
        self.assertEqual(album.conversion_status, "pending")
        self.assertEqual(sorted(os.listdir(album.old_path)), ["a.jpg", "b.png"])

    def test_upload_zip_keeps_only_images(self):
        archive = make_zip_upload("photos.zip", {
            "dossier/a.jpg": make_image_bytes(),
            "b.jpg": make_image_bytes(),
            "notes.txt": b"pas une image",
        })

        self.client.post(reverse("upload"), {"session_date": "2026-02-14", "compressed_file": archive})

        album = Album.objects.get()
        self.assertEqual(album.file_count, 2)
        self.assertEqual(sorted(os.listdir(album.old_path)), ["a.jpg", "b.jpg"])

    def test_upload_tar_gz(self):
        archive = make_tar_upload("photos.tar.gz", {
            "a.jpg": make_image_bytes(),
            "sous/b.jpg": make_image_bytes(),
        })

        self.client.post(reverse("upload"), {"session_date": "2026-02-14", "compressed_file": archive})

        album = Album.objects.get()
        self.assertEqual(album.file_count, 2)
        self.assertEqual(sorted(os.listdir(album.old_path)), ["a.jpg", "b.jpg"])

    def test_upload_without_files_is_rejected(self):
        self.client.post(reverse("upload"), {"session_date": "2026-02-14"})

        self.assertFalse(Album.objects.exists())


class ConversionTests(MediaTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.create_user()
        self.login(self.user)
        self.client.post(reverse("upload"), {
            "session_date": "2026-02-14",
            "photos": [
                make_upload("paysage.jpg", size=(4000, 3000)),
                make_upload("transparent.png", size=(800, 600), fmt="PNG"),
            ],
        })
        self.album = Album.objects.get()

    def test_conversion_by_worker_resizes_to_1920x1080_jpeg(self):
        response = self.client.post(reverse("convert"), {"album_id": self.album.id})
        self.assertRedirects(response, reverse("index"))
        run_pending_jobs()

        self.album.refresh_from_db()
        self.assertEqual(self.album.conversion_status, "completed")
        self.assertIsNotNone(self.album.conversion_date)
        files = sorted(os.listdir(self.album.old_path))
        self.assertEqual(files, ["paysage.jpg", "transparent.jpg"])
        with Image.open(os.path.join(self.album.old_path, "paysage.jpg")) as img:
            self.assertLessEqual(img.width, 1920)
            self.assertLessEqual(img.height, 1080)
            self.assertEqual(img.format, "JPEG")
        with Image.open(os.path.join(self.album.old_path, "transparent.jpg")) as img:
            self.assertEqual(img.size, (800, 600))
            self.assertEqual(img.mode, "RGB")

    def test_conversion_progress_endpoint(self):
        self.client.post(reverse("convert"), {"album_id": self.album.id})
        run_pending_jobs()

        response = self.client.get(reverse("conversion_progress", args=[self.album.id]))

        self.assertEqual(response.status_code, 200)
        data = response.json()
        self.assertEqual(data["status"], "completed")
        self.assertEqual(data["progress"], 100)

    def test_missing_source_folder_sets_error(self):
        self.album.old_path = os.path.join(self.media_root, "albums", "absent")
        self.album.save()

        self.client.post(reverse("convert"), {"album_id": self.album.id})
        run_pending_jobs()

        self.album.refresh_from_db()
        self.assertEqual(self.album.conversion_status, "error")
        self.assertIn("n'existe pas", self.album.conversion_error)


class DownloadTests(MediaTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.create_user()
        self.login(self.user)
        self.client.post(reverse("upload"), {
            "session_date": "2026-02-14",
            "photos": [make_upload("a.jpg"), make_upload("b.jpg")],
        })
        self.album = Album.objects.get()

    def test_download_returns_zip_with_all_files(self):
        response = self.client.get(reverse("download", args=[self.album.id]))

        self.assertEqual(response.status_code, 200)
        self.assertEqual(response["Content-Type"], "application/zip")
        self.assertIn('filename="2026-02-14.zip"', response["Content-Disposition"])
        content = b"".join(response.streaming_content) if response.streaming else response.content
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            self.assertEqual(sorted(archive.namelist()), ["a.jpg", "b.jpg"])

    def test_download_unknown_album_is_404(self):
        response = self.client.get(reverse("download", args=[999]))

        self.assertEqual(response.status_code, 404)


class DeleteTests(MediaTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.create_user()
        self.login(self.user)
        self.client.post(reverse("upload"), {"session_date": "2026-02-14", "photos": [make_upload("a.jpg")]})
        self.album = Album.objects.get()

    def test_delete_removes_folder_and_record(self):
        album_path = self.album.old_path

        response = self.client.post(reverse("delete"), {"album_id": self.album.id})

        self.assertRedirects(response, reverse("index"))
        self.assertFalse(Album.objects.exists())
        self.assertFalse(os.path.exists(album_path))


class AccessTests(MediaTestCase):
    def test_anonymous_user_is_redirected_to_login(self):
        response = self.client.get(reverse("index"))

        self.assertRedirects(response, reverse("login"))

    def test_unapproved_user_is_redirected_to_login(self):
        self.login(self.create_user(approved=False))

        response = self.client.get(reverse("index"))

        self.assertRedirects(response, reverse("login"))

    def test_login_refused_for_unapproved_user(self):
        self.create_user(username="bob", approved=False)

        self.client.post(reverse("login"), {"username": "bob", "password": "pw-test-123"})

        self.assertNotIn("_auth_user_id", self.client.session)

    def test_login_accepted_for_approved_user(self):
        self.create_user(username="carol")

        response = self.client.post(reverse("login"), {"username": "carol", "password": "pw-test-123"})

        self.assertRedirects(response, reverse("index"))
