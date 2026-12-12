"""Tests du stockage confiné (spec album-storage)."""
import io
import os
import tarfile

from django.core.files.uploadedfile import SimpleUploadedFile
from django.urls import reverse

from converter.models import Album
from converter.storage import UnsafePathError, safe_album_path

from .helpers import MediaTestCase, make_image_bytes, make_tar_upload, make_upload, make_zip_upload


class SafeAlbumPathTests(MediaTestCase):
    def test_accepts_path_under_albums_root(self):
        path = os.path.join(self.media_root, "albums", "12")

        self.assertEqual(safe_album_path(path), os.path.realpath(path))

    def test_rejects_albums_root_itself(self):
        with self.assertRaises(UnsafePathError):
            safe_album_path(os.path.join(self.media_root, "albums"))

    def test_rejects_parent_traversal(self):
        with self.assertRaises(UnsafePathError):
            safe_album_path(os.path.join(self.media_root, "albums", ".."))

    def test_rejects_symlink_escaping_root(self):
        albums = os.path.join(self.media_root, "albums")
        os.makedirs(albums)
        link = os.path.join(albums, "lien")
        os.symlink(self.media_root, link)

        with self.assertRaises(UnsafePathError):
            safe_album_path(link)


class AlbumDirectoryTests(MediaTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.create_user()
        self.login(self.user)

    def test_album_named_dotdot_is_rejected(self):
        # Le nom vient maintenant d'une date validée : un nom comme ".." ne peut plus être saisi
        self.client.post(reverse("upload"), {"session_date": "..", "photos": [make_upload("a.jpg")]})
        self.assertFalse(Album.objects.exists())

    def test_album_is_stored_under_its_id(self):
        self.client.post(reverse("upload"), {"session_date": "2026-02-14", "photos": [make_upload("a.jpg")]})

        album = Album.objects.get()
        self.assertEqual(album.name, "2026-02-14")
        expected = os.path.realpath(os.path.join(self.media_root, "albums", str(album.id)))
        self.assertEqual(album.old_path, expected)
        self.assertEqual(os.listdir(album.old_path), ["a.jpg"])

    def test_two_albums_with_same_name_do_not_overwrite(self):
        self.client.post(reverse("upload"), {"session_date": "2026-02-14", "photos": [make_upload("a.jpg")]})
        self.client.post(reverse("upload"), {"session_date": "2026-02-14", "photos": [make_upload("b.jpg")]})

        first, second = Album.objects.order_by("id")
        self.assertNotEqual(first.old_path, second.old_path)
        self.assertEqual(os.listdir(first.old_path), ["a.jpg"])
        self.assertEqual(os.listdir(second.old_path), ["b.jpg"])

    def test_album_owner_is_uploader(self):
        self.client.post(reverse("upload"), {"session_date": "2026-02-14", "photos": [make_upload("a.jpg")]})

        self.assertEqual(Album.objects.get().owner, self.user)

    def test_upload_without_valid_image_leaves_nothing(self):
        archive = make_zip_upload("vide.zip", {"notes.txt": b"rien"})

        self.client.post(reverse("upload"), {"session_date": "2026-02-14", "compressed_file": archive})

        self.assertFalse(Album.objects.exists())
        albums = os.path.join(self.media_root, "albums")
        self.assertEqual(os.listdir(albums) if os.path.exists(albums) else [], [])

    def test_delete_refuses_path_outside_albums_root(self):
        self.client.post(reverse("upload"), {"session_date": "2026-02-14", "photos": [make_upload("a.jpg")]})
        album = Album.objects.get()
        sentinel = os.path.join(self.media_root, "sentinel.txt")
        with open(sentinel, "w") as handle:
            handle.write("ne pas supprimer")
        album.old_path = self.media_root
        album.save()

        self.client.post(reverse("delete"), {"album_id": album.id})

        self.assertTrue(os.path.exists(sentinel))
        self.assertTrue(Album.objects.filter(id=album.id).exists())


class ArchiveExtractionTests(MediaTestCase):
    def setUp(self):
        super().setUp()
        self.login(self.create_user())

    def _files_outside_albums(self):
        albums = os.path.join(self.media_root, "albums")
        found = []
        for dirpath, _dirs, files in os.walk(self.media_root):
            if os.path.commonpath([albums, dirpath]) != albums:
                found.extend(files)
        return found

    def test_tar_member_with_parent_traversal_is_skipped(self):
        archive = make_tar_upload("evil.tar.gz", {
            "../../evil.jpg": make_image_bytes(),
            "ok.jpg": make_image_bytes(),
        })

        self.client.post(reverse("upload"), {"session_date": "2026-02-14", "compressed_file": archive})

        album = Album.objects.get()
        self.assertEqual(album.file_count, 1)
        self.assertEqual(os.listdir(album.old_path), ["ok.jpg"])
        self.assertEqual(self._files_outside_albums(), [])

    def test_tar_member_with_absolute_path_stays_inside(self):
        archive = make_tar_upload("abs.tar", {"/tmp/rcw-evil.jpg": make_image_bytes()}, mode="w")

        self.client.post(reverse("upload"), {"session_date": "2026-02-14", "compressed_file": archive})

        self.assertFalse(os.path.exists("/tmp/rcw-evil.jpg"))
        self.assertEqual(self._files_outside_albums(), [])

    def test_tar_symlink_member_is_skipped(self):
        buffer = io.BytesIO()
        with tarfile.open(fileobj=buffer, mode="w") as tar:
            link = tarfile.TarInfo("lien.jpg")
            link.type = tarfile.SYMTYPE
            link.linkname = "/etc/passwd"
            tar.addfile(link)
            data = make_image_bytes()
            info = tarfile.TarInfo("ok.jpg")
            info.size = len(data)
            tar.addfile(info, io.BytesIO(data))
        archive = SimpleUploadedFile("lien.tar", buffer.getvalue())

        self.client.post(reverse("upload"), {"session_date": "2026-02-14", "compressed_file": archive})

        album = Album.objects.get()
        self.assertEqual(os.listdir(album.old_path), ["ok.jpg"])

    def test_zip_member_with_absolute_path_stays_inside(self):
        archive = make_zip_upload("abs.zip", {
            "/tmp/rcw-evil.jpg": make_image_bytes(),
            "../evil2.jpg": make_image_bytes(),
        })

        self.client.post(reverse("upload"), {"session_date": "2026-02-14", "compressed_file": archive})

        self.assertFalse(os.path.exists("/tmp/rcw-evil.jpg"))
        self.assertEqual(self._files_outside_albums(), [])
