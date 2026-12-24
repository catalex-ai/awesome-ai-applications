import http.server
import io
import json
import os
import threading
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path
from unittest.mock import patch
from urllib.parse import parse_qs, unquote, urlparse

from appointments import gcal, keyfile
from appointments.keyfile import BadKey
from appointments.store import Conflict, Unavailable
from tests.base import Case

GOOD = {"installed": {"client_id": "1-a.apps.googleusercontent.com", "client_secret": "GOCSPX-abcdefghij", "auth_uri": keyfile.AUTH_URI, "token_uri": keyfile.TOKEN_URI}}


class FakeGoogle(http.server.BaseHTTPRequestHandler):
    events, primary_busy, version, fail, signed_out, requests, lose_answer = {}, [], 0, 0, False, [], False

    def log_message(self, *_):
        pass

    def reply(self, code, body=None):
        self.send_response(code)
        self.end_headers()
        self.wfile.write(json.dumps(body or {}).encode())

    def handle_any(self):
        cls, url = FakeGoogle, urlparse(self.path)
        raw = self.rfile.read(int(self.headers.get("Content-Length") or 0))
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        cls.requests.append((self.command, url.path))
        if url.path == "/token":
            return self.reply(400, {"error": "invalid_grant"}) if cls.signed_out else self.reply(200, {"access_token": "t", "expires_in": 3600, "refresh_token": "r", "scope": " ".join(gcal.NARROW)})
        if self.headers.get("Authorization") != "Bearer t":
            return self.reply(401)
        if cls.fail:
            cls.fail -= 1
            return self.reply(503)
        body, parts = json.loads(raw) if raw else None, [unquote(p) for p in url.path.strip("/").split("/")]
        if parts == ["freeBusy"]:
            low, high = body["timeMin"], body["timeMax"]
            span = [b for b in cls.primary_busy if datetime.fromisoformat(b["start"]) < datetime.fromisoformat(high) and datetime.fromisoformat(b["end"]) > datetime.fromisoformat(low)]
            return self.reply(200, {"calendars": {"primary": {"busy": span}}})
        if parts == ["calendars"]:
            return self.reply(200, {"id": "cal@group"})
        if len(parts) == 2:
            return self.reply(200, {"id": parts[1]}) if parts[1] == "cal@group" else self.reply(404)
        ident = parts[3] if len(parts) > 3 else None
        if self.command == "POST" or self.command == "PATCH":
            old = cls.events.get(ident)
            if self.command == "PATCH" and not old:
                return self.reply(404)
            if self.command == "PATCH" and self.headers.get("If-Match") not in (None, old["etag"]):
                return self.reply(412)
            if self.command == "POST" and body["id"] in cls.events:
                return self.reply(409)
            cls.version += 1
            cls.events[body.get("id") or ident] = (old or {}) | body | {"etag": f'"{cls.version}"'}
            if cls.lose_answer:
                cls.lose_answer = False
                return self.reply(500)
            return self.reply(200, cls.events[body.get("id") or ident])
        if ident:
            return self.reply(200, cls.events[ident]) if ident in cls.events else self.reply(404)
        found = [e for e in cls.events.values() if query.get("showDeleted") == "true" or e["status"] != "cancelled"]
        if "timeMin" in query:
            low, high = datetime.fromisoformat(query["timeMin"]), datetime.fromisoformat(query["timeMax"])
            found = [e for e in found if datetime.fromisoformat(e["start"]["dateTime"]) < high and datetime.fromisoformat(e["end"]["dateTime"]) > low]
        if "privateExtendedProperty" in query:
            key, value = query["privateExtendedProperty"].split("=")
            found = [e for e in found if e.get("extendedProperties", {}).get("private", {}).get(key) == value]
        page = int(query.get("pageToken", 0))  # one event a page: paging is always exercised
        return self.reply(200, {"items": found[page:page + 1], "timeZone": "Asia/Kolkata"} | ({"nextPageToken": str(page + 1)} if len(found) > page + 1 else {}))

    do_GET = do_POST = do_PATCH = handle_any


class GoogleCase(Case):
    def setUp(self):
        super().setUp()
        for name, value in dict(events={}, primary_busy=[], fail=0, signed_out=False, requests=[], lose_answer=False).items():
            setattr(FakeGoogle, name, value)
        server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), FakeGoogle)
        threading.Thread(target=server.serve_forever, args=(0.01,), daemon=True).start()
        self.addCleanup(server.server_close)
        self.addCleanup(server.shutdown)
        address = f"http://127.0.0.1:{server.server_port}"
        for name, value in (("API", address), ("TOKEN", address + "/token"), ("REVOKE", address + "/revoke")):
            patcher = patch.object(gcal, name, value)
            patcher.start()
            self.addCleanup(patcher.stop)
        self.store = gcal.GoogleStore({"client_id": "c", "client_secret": "s", "refresh_token": "r"}, "cal@group")
        self.desk._store = self.store


class CalendarTests(GoogleCase):
    def test_book_move_cancel_and_undo_in_google(self):
        asha = self.customer()
        booking = self.book(asha, "2027-01-05T10:00")
        event = FakeGoogle.events[booking]
        self.assertEqual((event["summary"], event["description"]), ("Asha", "+15550100001"))
        self.desk.move([{"booking_id": booking, "start": "2027-01-06T10:00"}])
        self.assertIn("2027-01-06", FakeGoogle.events[booking]["start"]["dateTime"])
        self.desk.cancel([booking])
        self.assertEqual(FakeGoogle.events[booking]["status"], "cancelled")
        self.desk.undo()
        self.assertEqual(len(self.desk.tell_first(asha)), 1)

    def test_busy_in_the_owners_main_calendar_is_not_offered(self):
        FakeGoogle.primary_busy = [{"start": "2027-01-05T03:30:00+00:00", "end": "2027-01-05T06:30:00+00:00"}]
        self.assertEqual(self.desk.day_overview("2027-01-05")["free_times"][0][11:16], "12:00")
        self.assertFalse(self.desk.create("Ben", "2027-01-05T10:00")["done"])

    def test_a_move_or_deletion_made_in_google_is_news(self):
        asha = self.customer()
        first, second = self.book(asha, "2027-01-05T10:00"), self.book(asha, "2027-01-06T10:00")
        FakeGoogle.events[first] |= {"start": {"dateTime": "2027-01-05T06:30:00Z"}, "end": {"dateTime": "2027-01-05T07:00:00Z"}}
        FakeGoogle.events[second]["status"] = "cancelled"
        self.assertEqual(self.desk.tell_first(asha), ["Your appointment on Tuesday 5 January at 10:00 am has been moved to Tuesday 5 January at 12:00 pm.",
                                                      "Your appointment on Wednesday 6 January at 10:00 am has been cancelled."])

    def test_an_event_changed_meanwhile_is_not_overwritten(self):
        booking = self.store.get(self.book(self.customer(), "2027-01-05T10:00"))
        FakeGoogle.events[booking["id"]]["etag"] = '"new"'
        with self.assertRaises(Conflict):
            self.store.update(booking | {"status": "cancelled"})

    def test_a_lost_answer_is_checked_not_repeated(self):
        asha = self.customer()
        offer = self.desk.propose(asha, "book", "2027-01-05T10:00")
        FakeGoogle.lose_answer = True
        self.assertTrue(self.desk.confirm(asha, offer["proposal_id"])["done"])
        self.assertEqual(len(FakeGoogle.events), 1)

    def test_google_being_down_never_falls_back_to_the_file(self):
        from appointments.tools import Session
        asha = self.customer()
        offer = self.desk.propose(asha, "book", "2027-01-05T10:00")
        FakeGoogle.fail = 50
        result = Session("customer", "ct_asha", '{"phone": "+15550100001"}', self.desk).call("confirm", {"proposal_id": offer["proposal_id"]})
        self.assertTrue(result["appointment_book_unavailable"])
        self.assertIsNone(self.read("bookings.json"))

    def test_an_ended_sign_in_says_how_to_fix_it(self):
        FakeGoogle.signed_out = True
        with self.assertRaisesRegex(Unavailable, "appointments connect google"):
            self.store.get("b1")

    def test_ids_fit_googles_rules(self):
        self.desk.create("Ben", "2027-01-05T10:00")
        self.desk.block("2027-01-06", "2027-01-06")
        for ident in FakeGoogle.events:
            self.assertRegex(ident, r"^[a-v0-9]{5,1024}$")

    def test_a_calendar_is_made_once_and_never_swapped(self):
        self.store.calendar = None
        self.assertEqual(self.store.make_calendar("Asia/Kolkata"), "cal@group")
        self.assertEqual(self.store.make_calendar("Asia/Kolkata"), "cal@group")
        self.store.calendar = "of-another-account"
        with self.assertRaises(gcal.CalendarHidden):
            self.store.make_calendar("Asia/Kolkata")

    def test_an_edit_that_got_lost_is_not_called_saved(self):
        desk = self.google_desk()
        booking = desk.create("Asha", "2027-01-05T10:00")["bookings"][0]["booking_id"]
        with patch.object(self.store, "_ask", self.lost_once(self.store._ask)), self.assertRaises(Unavailable):
            desk.edit(booking, minutes=120, title="Colour")
        self.assertEqual(self.store.get(booking)["title"], "")

    def test_a_sign_in_ending_midway_says_what_was_saved(self):
        desk = self.google_desk()
        for hour in range(10, 14):
            desk.create(f"P{hour}", f"2027-01-05T{hour}:00")
        ask, writes = self.store._ask, []

        def ends(method, path, *a, **k):
            if method == "PATCH":
                writes.append(path)
            if len(writes) > 2:
                raise Unavailable("The Google sign-in has ended.")
            return ask(method, path, *a, **k)

        with patch.object(self.store, "_ask", ends):
            result = desk.move_day("2027-01-05", "2027-01-06")
        self.assertEqual((result["done"], [b["name"] for b in result["bookings"]], [f["name"] for f in result["failed"]]), (False, ["P10", "P11"], ["P12", "P13"]))
        again = desk.move_day("2027-01-05", "2027-01-06")
        self.assertTrue(again["done"])
        desk.undo()
        desk.undo()
        self.assertEqual(len(desk.bookings("2027-01-05")["bookings"]), 4)

    def test_a_confirm_whose_answer_got_lost_is_still_followed(self):
        desk = self.google_desk()
        asha = self.customer()
        offer = desk.propose(asha, "book", "2027-01-05T10:00")
        get, calls = self.store.get, []

        def lost(ident):
            calls.append(ident)
            if len(calls) == 2:
                raise Unavailable("down")
            return get(ident)

        with patch.object(self.store, "get", lost), self.assertRaises(Unavailable):
            desk.confirm(asha, offer["proposal_id"])
        again = desk.confirm(asha, offer["proposal_id"])
        self.assertTrue(again["done"])
        self.assertEqual(desk.move([{"booking_id": again["booking"]["booking_id"], "start": "2027-01-06T10:00"}])["being_told"], ["Asha"])

    def test_a_long_closure_asks_google_little(self):
        desk = self.google_desk()
        for n in range(6):
            desk.create(f"P{n}", f"2027-01-05T{10 + n}:00", phone=f"+1555010030{n}")
        FakeGoogle.requests.clear()
        moved = desk.block("2027-01-05", "2027-02-05")["rescheduled"]
        self.assertEqual(moved[0]["when"], "Saturday 6 February at 9:00 am")
        self.assertLess(sum(path == "/freeBusy" for _, path in FakeGoogle.requests), 5)

    def google_desk(self):
        from appointments.desk import Desk
        self.desk = Desk(self.store, now=lambda: self.clock)
        return self.desk

    @staticmethod
    def lost_once(ask):
        def run(method, path, *a, **k):
            if method == "PATCH":
                raise Unavailable("down")
            return ask(method, path, *a, **k)
        return run

    def browse(self, change=lambda q: q):
        def open_page(address):
            query = {k: v[0] for k, v in parse_qs(urlparse(address).query).items()}
            self.assertEqual(query["code_challenge_method"], "S256")
            answer = change({"state": query["state"], "code": "x"})
            def visit():
                try:
                    urllib.request.urlopen(query["redirect_uri"] + "/?" + "&".join(f"{k}={v}" for k, v in answer.items()), timeout=5).read()
                except OSError:
                    pass
            threading.Thread(target=visit).start()
        return open_page

    def test_sign_in(self):
        client = {"client_id": "c", "client_secret": "s"}
        self.assertEqual(gcal.sign_in(client, open_page=self.browse(), say=lambda _: None)["refresh_token"], "r")
        with self.assertRaisesRegex(gcal.SignInFailed, "cancelled"):
            gcal.sign_in(client, open_page=self.browse(lambda q: {"state": q["state"], "error": "access_denied"}), say=lambda _: None)
        with self.assertRaisesRegex(gcal.SignInFailed, "wasn't finished"):
            gcal.sign_in(client, open_page=self.browse(lambda q: q | {"state": "forged"}), say=lambda _: None, limit=1)
        with self.assertRaisesRegex(gcal.SignInFailed, "wasn't ticked"):
            gcal.sign_in(client, scopes=(*gcal.NARROW, "other"), open_page=self.browse(), say=lambda _: None)


class KeyFileTests(Case):
    def put(self, name="client_secret_1.json", content=GOOD, folder=None):
        path = (folder or self.home) / name
        path.write_text(json.dumps(content) if not isinstance(content, str) else content)
        return path

    def test_only_googles_desktop_key_is_accepted(self):
        self.assertEqual(keyfile.load(self.put())["client_id"], "1-a.apps.googleusercontent.com")
        evil = {"installed": GOOD["installed"] | {"token_uri": "https://evil.example/token"}}
        for content in ("", "{}", "[]", {"web": GOOD["installed"]}, evil, "x" * 100_001):
            with self.subTest(content=str(content)[:30]), self.assertRaises(BadKey):
                keyfile.load(self.put(content=content))
        link = self.home / "link.json"
        link.symlink_to(self.put())
        for path in (link, self.home, self.home / "missing.json"):
            with self.assertRaises(BadKey):
                keyfile.load(path)

    def test_every_way_a_terminal_writes_a_dragged_path(self):
        path = self.put("client secret (1).json")
        escaped = str(path).replace(" ", "\\ ").replace("(", "\\(").replace(")", "\\)")
        for text in (str(path), f"'{path}' ", f'"{path}"\n', escaped + " ", "file://" + str(path).replace(" ", "%20")):
            with self.subTest(text=text):
                self.assertEqual(keyfile.dropped(text), path)

    def pipe(self, text):
        read, write = os.pipe()
        os.write(write, text.encode())
        self.addCleanup(os.close, write)
        source = os.fdopen(read)
        self.addCleanup(source.close)
        return source

    def test_downloads_and_dragging_both_work(self):
        said, folder = [], self.home / "Downloads"
        folder.mkdir()
        old = self.put("client_secret_old.json", folder=folder)
        os.utime(old, (1, 1))
        dragged = self.put("elsewhere.json")
        client, path = keyfile.wait(1000, said.append, self.pipe(f"nonsense\n{dragged}\n"), folder, every=0.05, limit=5)
        self.assertEqual((client["client_id"], path), ("1-a.apps.googleusercontent.com", None))
        self.assertIn("couldn't read", said[0])
        threading.Timer(0.2, lambda: self.put("client_secret_bad.json", "{}", folder)).start()
        threading.Timer(0.5, lambda: self.put("client_secret_new.json", folder=folder)).start()
        client, path = keyfile.wait(1000, said.append, self.pipe(""), folder, every=0.05, limit=5)
        self.assertEqual(path.name, "client_secret_new.json")
        os.remove(path)
        self.assertIsNone(keyfile.wait(1000, said.append, self.pipe("skip\n"), folder, every=0.05, limit=5))

    def test_a_key_seen_half_written_is_read_again(self):
        folder = self.home / "Downloads"
        folder.mkdir()
        self.put(content=json.dumps(GOOD)[:40], folder=folder)
        threading.Timer(0.3, lambda: self.put(folder=folder)).start()
        self.assertIsNotNone(keyfile.wait(0, lambda _: None, self.pipe(""), folder, every=0.05, limit=5))

    def test_closed_input_still_watches_downloads(self):
        folder = self.home / "Downloads"
        folder.mkdir()
        threading.Timer(0.2, lambda: self.put(folder=folder)).start()
        with open(os.devnull) as nothing:
            self.assertIsNotNone(keyfile.wait(0, lambda _: None, nothing, folder, every=0.05, limit=5))
