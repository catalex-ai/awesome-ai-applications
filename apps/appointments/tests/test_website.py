import http.client
import json
import os
import subprocess
import sys
import time
from datetime import datetime
from pathlib import Path

from appointments import files, settings
from tests.base import Case

APP = Path(__file__).resolve().parents[1]


class WebsiteTests(Case):
    """The real service, in its own process, on a free port."""

    def setUp(self):
        super().setUp()
        self.clock = datetime.now().astimezone()
        env = os.environ | {"PATH": "/usr/bin:/bin", "HOME": str(self.home)}
        service = subprocess.Popen([sys.executable, str(APP / "main.py"), "serve"], env=env, stdout=subprocess.DEVNULL, stderr=subprocess.PIPE)
        self.service = service
        self.addCleanup(service.stderr.close)
        self.addCleanup(service.wait)
        self.addCleanup(service.kill)
        for _ in range(200):
            self.info = files.read(self.home / "data/service.json", {})
            if self.info.get("port"):
                break
            time.sleep(0.05)
        self.host = f"localhost:{self.info['port']}"

    def test_it_stops_when_its_data_is_deleted(self):
        (self.home / "data").rename(self.home / "gone")
        self.assertEqual(self.service.wait(timeout=30), 0)

    def ask(self, method, path, body=None, cookie=True, **headers):
        connection = http.client.HTTPConnection("127.0.0.1", self.info["port"], timeout=20)
        send = {"Host": self.host} | ({"Cookie": "appointments=" + self.info["token"]} if cookie else {}) | ({"Origin": "http://" + self.host, "Content-Type": "application/json"} if method == "POST" else {})
        send |= {k.replace("_", "-"): v for k, v in headers.items()}
        connection.request(method, path, json.dumps(body) if body is not None else None, {k: v for k, v in send.items() if v is not None})
        reply = connection.getresponse()
        data = reply.read()
        connection.close()
        return reply.status, (json.loads(data) if reply.getheader("Content-Type", "").startswith("application/json") else data), reply

    def test_only_this_computers_page_gets_in(self):
        self.assertEqual(self.ask("GET", "/", cookie=False)[0], 403)
        self.assertEqual(self.ask("GET", "/?key=wrong", cookie=False)[0], 403)
        # A redirect here would lock out anyone who clicked the link on another page.
        status, _, reply = self.ask("GET", "/?key=" + self.info["token"], cookie=False)
        self.assertEqual((status, reply.getheader("Location")), (200, None))
        self.assertIn("HttpOnly; SameSite=Strict", reply.getheader("Set-Cookie"))
        self.assertEqual(self.ask("GET", "/")[0], 200)
        do = {"tool": "undo_last_change"}
        for headers in ({"Host": "evil.example"}, {"Origin": "https://evil.example"}, {"Origin": None}, {"Origin": "null"}, {"Cookie": "appointments=x"}):
            with self.subTest(headers=headers):
                self.assertEqual(self.ask("POST", "/api/do", do, **headers)[0], 403)
        self.assertEqual(self.ask("GET", "/api/week", Host="evil.example")[0], 403)
        self.assertEqual(self.ask("POST", "/api/do", do, Content_Type="text/plain")[0], 400)
        self.assertEqual(self.ask("GET", "/../data/settings.json")[0], 404)

    def test_book_move_and_change_settings(self):
        day = self.ask("GET", "/api/week")[1]["to"]
        made = self.ask("POST", "/api/do", {"tool": "create_booking", "arguments": {"name": "<b>Asha</b>", "start": day + "T16:00"}})[1]
        self.assertTrue(made["done"], made)
        shown = self.ask("GET", "/api/week")[1]["bookings"]
        self.assertEqual(shown[0]["name"], "<b>Asha</b>")
        taken = self.ask("POST", "/api/do", {"tool": "create_booking", "arguments": {"name": "Ben", "start": day + "T16:00"}})[1]
        self.assertFalse(taken["done"])
        asked = self.ask("POST", "/api/settings", {"changes": {"days": "daily", "hours": "9:00-12:00"}})[1]
        if shown[0]["start"][:10] and asked["done"] is False:
            self.assertEqual(len(asked["bookings_outside_hours"]), 1)
            self.assertTrue(self.ask("POST", "/api/settings", {"changes": {"hours": "9:00-12:00"}, "sure": True})[1]["done"])
        self.assertEqual(settings.load()["hours"], ["09:00", "12:00"])
        self.assertFalse(self.ask("POST", "/api/settings", {"changes": {"duration": "x"}})[1]["done"])
        self.assertFalse(self.ask("POST", "/api/do", {"tool": "confirm", "arguments": {}})[1]["done"])
        self.assertFalse(self.ask("POST", "/api/google", {"key": "{}"})[1]["done"])

    def test_the_page_never_builds_html_from_data(self):
        page = (APP / "web/index.html").read_text()
        for unsafe in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "http://", "https://"):
            self.assertNotIn(unsafe, page)
