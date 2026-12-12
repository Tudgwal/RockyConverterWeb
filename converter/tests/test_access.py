"""Tests de propriété des albums et du téléchargement en streaming (specs album-access, album-download)."""
import io
import os
import tempfile
import zipfile

from django.urls import reverse

from converter.models import Album

from .helpers import MediaTestCase, make_upload


class OwnershipTests(MediaTestCase):
    def setUp(self):
        super().setUp()
        self.alice = self.create_user("alice")
        self.bob = self.create_user("bob")
        self.login(self.alice)
        self.client.post(reverse("upload"), {"session_date": "2026-02-14", "photos": [make_upload("a.jpg")]})
        self.album = Album.objects.get()
        self.login(self.bob)

    # On lit la liste passée au template : le message flash de l'upload d'Alice
    # (cookie partagé par le client de test) contient aussi le nom de l'album.
    def test_index_lists_only_own_albums(self):
        response = self.client.get(reverse("index"))

        self.assertEqual(list(response.context["latest_album_list"]), [])

    def test_owner_sees_own_album(self):
        self.login(self.alice)

        response = self.client.get(reverse("index"))

        self.assertEqual(list(response.context["latest_album_list"]), [self.album])

    def test_delete_other_users_album_is_404(self):
        response = self.client.post(reverse("delete"), {"album_id": self.album.id})

        self.assertEqual(response.status_code, 404)
        self.assertTrue(Album.objects.filter(id=self.album.id).exists())
        self.assertTrue(os.path.exists(self.album.old_path))

    def test_convert_other_users_album_is_404(self):
        response = self.client.post(reverse("convert"), {"album_id": self.album.id})

        self.assertEqual(response.status_code, 404)
        self.album.refresh_from_db()
        self.assertEqual(self.album.conversion_status, "pending")

    def test_download_other_users_album_is_404(self):
        response = self.client.get(reverse("download", args=[self.album.id]))

        self.assertEqual(response.status_code, 404)

    def test_progress_other_users_album_is_404(self):
        response = self.client.get(reverse("conversion_progress", args=[self.album.id]))

        self.assertEqual(response.status_code, 404)


class LegacyAlbumTests(MediaTestCase):
    def setUp(self):
        super().setUp()
        album_dir = os.path.join(self.media_root, "albums", "Ancien")
        os.makedirs(album_dir)
        self.legacy = Album.objects.create(name="Ancien album", old_path=album_dir, file_count=0)

    def test_staff_sees_albums_without_owner(self):
        self.login(self.create_user("admin", is_staff=True))

        response = self.client.get(reverse("index"))

        self.assertEqual(list(response.context["latest_album_list"]), [self.legacy])

    def test_regular_user_does_not_see_albums_without_owner(self):
        self.login(self.create_user("membre"))

        response = self.client.get(reverse("index"))

        self.assertEqual(list(response.context["latest_album_list"]), [])


class DebugRouteTests(MediaTestCase):
    def test_debug_route_is_gone(self):
        self.login(self.create_user())

        response = self.client.get("/debug/")

        self.assertEqual(response.status_code, 404)


class StreamingDownloadTests(MediaTestCase):
    def setUp(self):
        super().setUp()
        self.login(self.create_user())
        self.client.post(reverse("upload"), {
            "session_date": "2026-02-14",
            "photos": [make_upload(f"{i}.jpg") for i in range(3)],
        })
        self.album = Album.objects.get()

    def test_download_is_streamed_from_a_file(self):
        response = self.client.get(reverse("download", args=[self.album.id]))

        self.assertTrue(response.streaming)
        self.assertEqual(response["Content-Type"], "application/zip")
        content = b"".join(response.streaming_content)
        response.close()
        with zipfile.ZipFile(io.BytesIO(content)) as archive:
            self.assertEqual(sorted(archive.namelist()), ["0.jpg", "1.jpg", "2.jpg"])
            self.assertTrue(all(info.compress_type == zipfile.ZIP_STORED for info in archive.infolist()))

    def test_no_temporary_zip_left_on_disk(self):
        tmp = tempfile.gettempdir()
        before = {f for f in os.listdir(tmp) if f.endswith(".zip")}

        response = self.client.get(reverse("download", args=[self.album.id]))
        response.close()  # client qui coupe sans tout lire

        after = {f for f in os.listdir(tmp) if f.endswith(".zip")}
        self.assertEqual(after - before, set())

    def test_album_name_without_safe_characters_gets_fallback_filename(self):
        Album.objects.filter(id=self.album.id).update(name="!!!")

        response = self.client.get(reverse("download", args=[self.album.id]))
        response.close()

        self.assertIn(f'filename="album_{self.album.id}.zip"', response["Content-Disposition"])
