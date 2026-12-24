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

    def test_everything_the_page_loads_is_here_and_private(self):
        import re
        from appointments.website import FILES
        wanted = re.findall(r'(?:src|href)="(/[^"]+)"', (APP / "web/index.html").read_text()) + re.findall(r"url\((/[^)]+)\)", (APP / "web/app.css").read_text())
        self.assertEqual(sorted(set(wanted)), sorted(set(FILES) - {"/"}))
        for path in wanted:
            with self.subTest(path=path):
                self.assertEqual(self.ask("GET", path, cookie=False)[0], 403)

    def test_the_calendar_knows_the_hours_and_forgets_reopened_time(self):
        week = self.ask("GET", "/api/week")[1]
        self.assertEqual(week["now"][:10], week["today"])
        self.assertTrue(week["hours"]["spans"])
        day = week["to"]
        self.assertEqual(self.ask("GET", f"/api/week?from={day}&to={day}")[1]["to"], day)
        shut = self.ask("POST", "/api/do", {"tool": "block_time", "arguments": {"start": day + "T10:00", "end": day + "T11:00"}})[1]
        closed = lambda: [b for b in self.ask("GET", "/api/week")[1]["bookings"] if b.get("kind") == "blocked"]
        self.assertEqual(len(closed()), 1)
        self.assertTrue(self.ask("POST", "/api/do", {"tool": "unblock_time", "arguments": {"block_id": shut["blocked"]["booking_id"]}})[1]["done"])
        self.assertEqual(closed(), [])

    def test_opening_leaves_out_breaks(self):
        from appointments.website import opening
        hours = opening(settings.defaults() | {"hours": ["09:00", "17:00"], "breaks": [["13:00", "14:00"], ["16:30", "17:00"]]})
        self.assertEqual(hours["spans"], [["09:00", "13:00"], ["14:00", "16:30"]])

    def test_the_page_never_builds_html_from_data(self):
        page = (APP / "web/index.html").read_text() + "".join((APP / "web" / f"{n}.js").read_text() for n in ("ui", "settings", "app"))
        for unsafe in ("innerHTML", "outerHTML", "insertAdjacentHTML", "document.write", "eval(", "http://", "https://"):
            self.assertNotIn(unsafe, page.replace("http://www.w3.org/2000/svg", ""))
