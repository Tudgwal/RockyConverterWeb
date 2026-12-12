"""Date de séance à la place du nom d'album (change add-google-drive-export)."""
import datetime

from django.urls import reverse

from converter.models import Album

from .helpers import MediaTestCase, make_upload

XHR = {"HTTP_X_REQUESTED_WITH": "XMLHttpRequest"}


class SessionDateTests(MediaTestCase):
    def setUp(self):
        super().setUp()
        self.user = self.create_user()
        self.login(self.user)

    def test_upload_page_asks_for_session_date(self):
        response = self.client.get(reverse("upload"))
        self.assertContains(response, "Date de la séance")
        self.assertContains(response, 'type="date"')
        self.assertNotContains(response, "Nom de l'album")

    def test_album_takes_the_session_date_as_name(self):
        self.client.post(reverse("upload"), {"session_date": "2026-02-14", "photos": [make_upload("a.jpg")]})

        album = Album.objects.get()
        self.assertEqual(album.session_date, datetime.date(2026, 2, 14))
        self.assertEqual(album.name, "2026-02-14")

    def test_other_formats_are_rejected(self):
        for value in ["14/02/2026", "2026-2-30", "Séance Rocky", ""]:
            with self.subTest(value=value):
                response = self.client.post(reverse("upload"),
                                            {"session_date": value, "photos": [make_upload("a.jpg")]}, **XHR)
                self.assertEqual(response.status_code, 400)
                self.assertIn("session_date", response.json()["errors"][0])
        self.assertFalse(Album.objects.exists())

    def test_invalid_date_message(self):
        response = self.client.post(reverse("upload"),
                                    {"session_date": "14/02/2026", "photos": [make_upload("a.jpg")]}, **XHR)
        self.assertIn("format attendu AAAA-MM-JJ", response.json()["errors"][0])

    def test_legacy_album_without_date_still_listed(self):
        legacy = Album.objects.create(name="Séance Rocky 2026-02-14", owner=self.user)
        response = self.client.get(reverse("index"))
        self.assertIn(legacy, list(response.context["latest_album_list"]))
        self.assertContains(response, "Séance Rocky 2026-02-14")
