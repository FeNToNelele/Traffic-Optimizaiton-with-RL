import json
import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path
from unittest import mock

from lampion import app, city

TOWNS = [{"name": "Gyöngyös", "slug": "gyongyos", "residents": 25000, "bbox": ""},
         {"name": "Makó", "slug": "mako", "residents": 20000, "bbox": ""}]


class ServerTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        ready = Path(folder.name) / "outputs" / "gyongyos" / "app.json"
        ready.parent.mkdir(parents=True)
        ready.write_text('{"name": "Gyöngyös"}', encoding="utf-8")
        for patch in (mock.patch.object(city, "town_list", lambda: TOWNS), mock.patch.object(app, "ROOT", Path(folder.name))):
            patch.start()
            self.addCleanup(patch.stop)
        server = ThreadingHTTPServer(("127.0.0.1", 0), app.Handler)
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        threading.Thread(target=server.serve_forever, daemon=True).start()
        self.url = f"http://127.0.0.1:{server.server_port}"

    def ask(self, path, body=None, **headers):
        """(status, answer)"""
        data = None if body is None else json.dumps(body).encode()
        request = urllib.request.Request(self.url + path, data, {"Content-Type": "application/json", **headers})
        try:
            with urllib.request.urlopen(request) as answer:
                return answer.status, answer.read()
        except urllib.error.HTTPError as e:
            with e:
                return e.code, e.read()

    def test_only_finished_towns_can_be_opened(self):
        self.assertEqual([t["ready"] for t in json.loads(self.ask("/api/towns")[1])], [True, False])
        self.assertEqual(json.loads(self.ask("/api/town/gyongyos")[1]), {"name": "Gyöngyös"})
        self.assertEqual(self.ask("/api/town/mako")[0], 404)

    def test_files_outside_the_app_cannot_be_read(self):
        for path in ("/../.env", "/.env", "/api/town/../../.env", "/api/plans/..%2f..%2f.env"):
            self.assertEqual(self.ask(path)[0], 404)

    def test_other_web_pages_are_refused(self):
        with mock.patch.object(app.JOB, "start") as start:
            self.assertEqual(self.ask("/api/run", {"slug": "mako"}, Origin="http://evil.example")[0], 403)
            self.assertEqual(self.ask("/api/run", {"slug": "mako"}, Host="evil.example")[0], 403)
            self.assertEqual(self.ask("/api/run", {"slug": "mako"}, **{"Content-Type": "text/plain"})[0], 403)
            start.assert_not_called()

    def test_a_calculation_starts_only_for_a_known_town(self):
        with mock.patch.object(app.JOB, "start", return_value=True) as start:
            self.assertEqual(self.ask("/api/run", {"slug": "atlantis"})[0], 404)
            self.assertEqual(json.loads(self.ask("/api/run", {"slug": "mako"})[1]), {"started": True})
            start.assert_called_once_with(TOWNS[1])

    def test_the_page_and_its_files_are_served(self):
        for path, words in (("/", b"<!doctype html>"), ("/app.js", b"use strict"), ("/app.css", b":root"), ("/serif.woff2", b"wOF2")):
            self.assertIn(words, self.ask(path)[1])


class CityTest(unittest.TestCase):
    def test_folder_names_are_plain(self):
        self.assertEqual([city.slug(n) for n in ("Gyöngyös", "Győr", "Hódmezővásárhely")], ["gyongyos", "gyor", "hodmezovasarhely"])


if __name__ == "__main__":
    unittest.main()
