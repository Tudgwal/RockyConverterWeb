"""Tests du worker de conversion (spec album-conversion)."""
import io
import pathlib
import time

from django.core.management import call_command
from django.urls import reverse

from converter import jobs
from converter.models import Album

from .helpers import MediaTestCase, make_upload


class QueueTests(MediaTestCase):
    def setUp(self):
        super().setUp()
        self.login(self.create_user())
        self.client.post(reverse("upload"), {"session_date": "2026-02-14", "photos": [make_upload("a.jpg")]})
        self.album = Album.objects.get()

    def test_convert_request_only_queues(self):
        start = time.monotonic()

        response = self.client.post(reverse("convert"), {"album_id": self.album.id})

        self.assertLess(time.monotonic() - start, 2)
        self.assertRedirects(response, reverse("index"))
        self.album.refresh_from_db()
        self.assertEqual(self.album.conversion_status, "queued")
        self.assertEqual(self.album.conversion_progress, 0)

    def test_convert_request_json_response(self):
        response = self.client.post(
            reverse("convert"), {"album_id": self.album.id}, HTTP_X_REQUESTED_WITH="XMLHttpRequest")

        self.assertEqual(response.json()["success"], True)
        self.album.refresh_from_db()
        self.assertEqual(self.album.conversion_status, "queued")

    def test_already_queued_album_is_not_reset(self):
        Album.objects.filter(id=self.album.id).update(conversion_status="converting", conversion_progress=40)

        self.client.post(reverse("convert"), {"album_id": self.album.id})

        self.album.refresh_from_db()
        self.assertEqual(self.album.conversion_status, "converting")
        self.assertEqual(self.album.conversion_progress, 40)

    def test_progress_endpoint_reports_queued(self):
        self.client.post(reverse("convert"), {"album_id": self.album.id})

        data = self.client.get(reverse("conversion_progress", args=[self.album.id])).json()

        self.assertEqual(data["status"], "queued")


class WorkerTests(MediaTestCase):
    def setUp(self):
        super().setUp()
        self.login(self.create_user())

    def _queued_album(self, name):
        self.client.post(reverse("upload"), {"session_date": "2026-02-14", "photos": [make_upload(f"{name}.jpg")]})
        album = Album.objects.latest("id")
        self.client.post(reverse("convert"), {"album_id": album.id})
        return album

    def test_worker_once_processes_queue_oldest_first(self):
        first = self._queued_album("premier")
        second = self._queued_album("second")
        order = []
        original = jobs.convert_album

        def recording_convert(album):
            order.append(album.id)
            original(album)

        jobs.convert_album = recording_convert
        self.addCleanup(setattr, jobs, "convert_album", original)

        call_command("run_jobs", "--once", stdout=io.StringIO())

        self.assertEqual(order, [first.id, second.id])
        for album in (first, second):
            album.refresh_from_db()
            self.assertEqual(album.conversion_status, "completed")
            self.assertEqual(album.conversion_progress, 100)

    def test_worker_start_marks_interrupted_conversions_as_error(self):
        album = self._queued_album("coupe")
        Album.objects.filter(id=album.id).update(conversion_status="converting", conversion_progress=30)

        out = io.StringIO()
        call_command("run_jobs", "--once", stdout=out)

        album.refresh_from_db()
        self.assertEqual(album.conversion_status, "error")
        self.assertEqual(album.conversion_error, jobs.INTERRUPTED_MESSAGE)
        self.assertIn("1 conversion(s) interrompue(s)", out.getvalue())

    def test_interrupted_album_can_be_requeued_and_converted(self):
        album = self._queued_album("relance")
        Album.objects.filter(id=album.id).update(conversion_status="converting")
        jobs.recover_interrupted_jobs()

        self.client.post(reverse("convert"), {"album_id": album.id})
        jobs.run_pending_jobs()

        album.refresh_from_db()
        self.assertEqual(album.conversion_status, "completed")
        self.assertEqual(album.conversion_error, "")

    def test_claim_skips_album_already_taken(self):
        album = self._queued_album("pris")
        Album.objects.filter(id=album.id).update(conversion_status="converting")

        self.assertIsNone(jobs.claim_next_album())


class NoThreadTests(MediaTestCase):
    def test_converter_package_does_not_use_threads(self):
        package = pathlib.Path(jobs.__file__).parent
        offenders = [
            str(path.relative_to(package))
            for path in package.rglob("*.py")
            if "tests" not in path.parts and "threading" in path.read_text(encoding="utf-8")
        ]

        self.assertEqual(offenders, [])
