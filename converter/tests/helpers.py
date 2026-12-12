"""Outils partagés par les tests : MEDIA_ROOT temporaire, utilisateurs, images et archives."""
import io
import shutil
import tarfile
import tempfile
import zipfile

from django.contrib.auth.models import User
from django.core.files.uploadedfile import SimpleUploadedFile
from django.test import TestCase, override_settings
from PIL import Image


def make_image_bytes(size=(3000, 2000), fmt="JPEG", color=(200, 30, 30)):
    """Retourne le contenu binaire d'une image unie."""
    buffer = io.BytesIO()
    mode = "RGBA" if fmt == "PNG" else "RGB"
    Image.new(mode, size, color).save(buffer, fmt)
    return buffer.getvalue()


def make_upload(name, size=(3000, 2000), fmt="JPEG"):
    content_type = "image/png" if fmt == "PNG" else "image/jpeg"
    return SimpleUploadedFile(name, make_image_bytes(size, fmt), content_type=content_type)


def make_zip_upload(name, members):
    """members : dict {chemin dans l'archive: bytes}."""
    buffer = io.BytesIO()
    with zipfile.ZipFile(buffer, "w") as archive:
        for member, data in members.items():
            archive.writestr(member, data)
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="application/zip")


def make_tar_upload(name, members, mode="w:gz"):
    """members : dict {chemin dans l'archive: bytes}."""
    buffer = io.BytesIO()
    with tarfile.open(fileobj=buffer, mode=mode) as archive:
        for member, data in members.items():
            info = tarfile.TarInfo(member)
            info.size = len(data)
            archive.addfile(info, io.BytesIO(data))
    return SimpleUploadedFile(name, buffer.getvalue(), content_type="application/gzip")


class MediaTestCase(TestCase):
    """TestCase avec un MEDIA_ROOT temporaire propre à chaque test."""

    def setUp(self):
        super().setUp()
        self.media_root = tempfile.mkdtemp(prefix="rcw-test-media-")
        self.addCleanup(shutil.rmtree, self.media_root, ignore_errors=True)
        settings_override = override_settings(MEDIA_ROOT=self.media_root)
        settings_override.enable()
        self.addCleanup(settings_override.disable)

    def create_user(self, username="alice", approved=True, google_allowed=False, **extra):
        user = User.objects.create_user(username=username, password="pw-test-123", **extra)
        user.userprofile.approved = approved
        user.userprofile.google_allowed = google_allowed
        user.userprofile.save()
        return user

    def login(self, user):
        self.client.force_login(user)
