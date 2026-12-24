"""Google Calendar: the person's own key, sign-in, and the calendar as the
appointment book. The key and sign-in live in the macOS Keychain."""
import base64
import hashlib
import http.server
import json
import secrets
import socket
import subprocess
import threading
import time as clock
import urllib.error
import urllib.request
import webbrowser
from datetime import datetime, timedelta
from urllib.parse import parse_qs, quote, urlencode, urlparse
from zoneinfo import ZoneInfo

from . import files
from .store import Conflict, Unavailable, moment, same_booking

API = "https://www.googleapis.com/calendar/v3"
AUTH, TOKEN = "https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token"
REVOKE = "https://oauth2.googleapis.com/revoke"
# Only a calendar this app makes, and when the person is busy. WIDE is asked for
# only if Google refuses the narrow pair for the person's key.
NARROW = ("https://www.googleapis.com/auth/calendar.app.created", "https://www.googleapis.com/auth/calendar.freebusy")
WIDE = ("https://www.googleapis.com/auth/calendar",)
KEYCHAIN = ("-a", "appointments", "-s", "Appointments Google Calendar")
FLAGS = ("late", "loose")
FIELDS = ("kind", "status", "mode", "customer", "name", "phone", "title", "note", "by")


class SignInFailed(Exception):
    pass


class CalendarHidden(Exception):
    """This Google sign-in can't see the calendar that holds the bookings."""


def keychain_save(value):
    data = json.dumps(value).encode().hex()
    # Through stdin, so the secret is never visible in the process list.
    line = " ".join(["add-generic-password", "-U", *(f'"{x}"' if " " in x else x for x in KEYCHAIN), "-X", data]) + "\n"
    done = subprocess.run(["/usr/bin/security", "-i"], input=line, capture_output=True, text=True)
    if done.returncode or keychain_load() != value:
        raise Unavailable("I couldn't save the Google sign-in in your Keychain.")


def keychain_load():
    done = subprocess.run(["/usr/bin/security", "find-generic-password", *KEYCHAIN, "-w"], capture_output=True, text=True)
    try:
        return json.loads(done.stdout) if done.returncode == 0 else None
    except ValueError:
        return None


def keychain_forget():
    subprocess.run(["/usr/bin/security", "delete-generic-password", *KEYCHAIN], capture_output=True)


def _post_form(url, fields):
    request = urllib.request.Request(url, urlencode(fields).encode(), {"Content-Type": "application/x-www-form-urlencoded"})
    with urllib.request.urlopen(request, timeout=30) as reply:
        return json.loads(reply.read() or b"{}")


def sign_in(client, scopes=NARROW, open_page=webbrowser.open, say=print, limit=300):
    """Google's sign-in in the browser. Returns what the Keychain keeps."""
    verifier, expected, answer = secrets.token_urlsafe(48), secrets.token_urlsafe(24), {}
    done = threading.Event()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            seen = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            ours = secrets.compare_digest(seen.get("state", ""), expected)
            self.send_response(200 if ours else 400)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.end_headers()
            self.wfile.write("<p style='font:18px system-ui;margin:3em'>Done. You can close this page and go back to Appointments.</p>".encode()
                             if ours else b"Not a sign-in answer.")
            if ours:
                answer.update(seen)
                done.set()

        def log_message(self, *_):
            pass

    server = http.server.ThreadingHTTPServer(("127.0.0.1", 0), Handler)
    threading.Thread(target=server.serve_forever, args=(0.05,), daemon=True).start()
    try:
        redirect = f"http://127.0.0.1:{server.server_port}"
        challenge = base64.urlsafe_b64encode(hashlib.sha256(verifier.encode()).digest()).rstrip(b"=").decode()
        address = AUTH + "?" + urlencode({"client_id": client["client_id"], "redirect_uri": redirect, "response_type": "code", "scope": " ".join(scopes),
                                          "state": expected, "code_challenge": challenge, "code_challenge_method": "S256", "access_type": "offline", "prompt": "consent"})
        say(f"  If the browser didn't open, use this link:\n  {address}")
        open_page(address)
        if not done.wait(limit):
            raise SignInFailed("Google's sign-in wasn't finished.")
        if "code" not in answer:
            raise SignInFailed("Google's sign-in was cancelled." if answer.get("error") == "access_denied" else "Google refused the sign-in.")
        try:
            tokens = _post_form(TOKEN, {"client_id": client["client_id"], "client_secret": client["client_secret"], "code": answer["code"],
                                        "code_verifier": verifier, "grant_type": "authorization_code", "redirect_uri": redirect})
        except (urllib.error.URLError, OSError, ValueError):
            raise SignInFailed("Google didn't complete the sign-in.") from None
    finally:
        server.shutdown()
        server.server_close()
    if not tokens.get("refresh_token"):
        raise SignInFailed("Google didn't give lasting access.")
    if set(scopes) - set(tokens.get("scope", "").split()):
        raise SignInFailed("Calendar access wasn't ticked on Google's page.")
    return client | {"refresh_token": tokens["refresh_token"]} | (
        {"ends": int(clock.time()) + tokens["refresh_token_expires_in"]} if tokens.get("refresh_token_expires_in") else {})


def disconnect():
    saved = keychain_load()
    if saved:
        try:
            _post_form(REVOKE, {"token": saved["refresh_token"]})
        except (urllib.error.URLError, OSError, ValueError):
            pass
        keychain_forget()


class GoogleStore:
    where = "Google Calendar"

    def __init__(self, sign_in_data, calendar=None):
        self.auth, self.calendar, self.token, self.until = sign_in_data, calendar, None, 0

    @classmethod
    def connect(cls):
        saved, calendar = keychain_load(), files.read(files.data_dir() / "install.json", {}).get("calendar")
        if not saved or not calendar:
            raise Unavailable("Google Calendar isn't connected. On the Mac, run: appointments connect google")
        return cls(saved, calendar)

    # --- requests

    def _access(self):
        if clock.time() > self.until - 60:
            try:
                reply = _post_form(TOKEN, {"client_id": self.auth["client_id"], "client_secret": self.auth["client_secret"],
                                           "refresh_token": self.auth["refresh_token"], "grant_type": "refresh_token"})
            except urllib.error.HTTPError as problem:
                if problem.code in (400, 401):
                    raise Unavailable("The Google sign-in has ended. On the Mac, run: appointments connect google") from None
                raise Unavailable("Google Calendar can't be reached right now.") from None
            except (OSError, ValueError):
                raise Unavailable("Google Calendar can't be reached right now.") from None
            self.token, self.until = reply["access_token"], clock.time() + reply.get("expires_in", 3000)
        return self.token

    def _ask(self, method, path, query=None, body=None, etag=None):
        address = API + path + ("?" + urlencode(query, doseq=True) if query else "")
        headers = {"Authorization": "Bearer " + self._access(), "Content-Type": "application/json"} | ({"If-Match": etag} if etag else {})
        request = urllib.request.Request(address, json.dumps(body).encode() if body is not None else None, headers, method=method)
        try:
            with urllib.request.urlopen(request, timeout=30) as reply:
                return json.loads(reply.read() or b"{}")
        except urllib.error.HTTPError as problem:
            if problem.code in (404, 410):
                return None
            if problem.code in (409, 412):
                raise Conflict("The booking changed in Google Calendar in the meantime. Read it again.") from None
            raise Unavailable("Google Calendar can't be reached right now." if problem.code >= 500 or problem.code == 429
                              else f"Google Calendar refused that ({problem.code}). On the Mac, run: appointments status") from None
        except (OSError, ValueError):
            raise Unavailable("Google Calendar can't be reached right now.") from None

    def _events(self, path=""):
        return f"/calendars/{quote(self.calendar, safe='')}/events{path}"

    def make_calendar(self, timezone):
        """The calendar from an earlier setup, or a new one if there was none."""
        if self.calendar and not self._ask("GET", "/calendars/" + quote(self.calendar, safe="")):
            raise CalendarHidden
        if not self.calendar:
            made = self._ask("POST", "/calendars", body={"summary": "Appointments", "timeZone": timezone})
            if not made:
                raise Unavailable("Google didn't create the Appointments calendar.")
            self.calendar = made["id"]
        self.busy(datetime.now().astimezone(), datetime.now().astimezone() + timedelta(days=1))
        return self.calendar

    # --- events

    @staticmethod
    def _decode(event, zone="UTC"):
        private = event.get("extendedProperties", {}).get("private", {})
        booking = {k: private.get(k, "") for k in FIELDS} if private.get("app") == "appointments" else {
            k: "" for k in FIELDS} | {"kind": "external", "status": "confirmed", "mode": "times", "title": event.get("summary", "")}
        for k in ("start", "end"):
            value = event.get(k, {})
            if "dateTime" in value:
                booking[k] = value["dateTime"].replace("Z", "+00:00")
            elif "date" in value:
                booking[k] = datetime.fromisoformat(value["date"]).replace(tzinfo=ZoneInfo(zone)).isoformat()
            else:
                return None
        booking["status"] = "cancelled" if event.get("status") == "cancelled" else "missed" if private.get("status") == "missed" else "confirmed"
        for flag in FLAGS:
            if private.get(flag) == "yes":
                booking[flag] = True
        if event.get("transparency") == "transparent" and booking["kind"] == "external":
            booking["free"] = True
        return booking | {"id": event["id"], "etag": event.get("etag")}

    @staticmethod
    def _encode(b):
        summary = " – ".join(x for x in (b["name"], b.get("title")) if x) if b["kind"] == "booking" else b.get("title") or "Closed"
        about = "\n".join(x for x in (b.get("phone"), b.get("note")) if x)
        private = {k: str(b.get(k) or "") for k in FIELDS} | {"app": "appointments"} | {f: "yes" if b.get(f) else "no" for f in FLAGS}
        return {"summary": summary, "description": about, "status": "cancelled" if b["status"] == "cancelled" else "confirmed",
                "start": {"dateTime": b["start"]}, "end": {"dateTime": b["end"]}, "extendedProperties": {"private": private}}

    def _list(self, **query):
        found, page = [], None
        while True:
            reply = self._ask("GET", self._events(), query | {"singleEvents": "true", "maxResults": 2500} | ({"pageToken": page} if page else {}))
            if reply is None:
                raise Unavailable("The Appointments calendar is gone from Google. On the Mac, run: appointments connect google")
            found += [b for e in reply.get("items", []) if (b := self._decode(e, reply.get("timeZone", "UTC")))]
            page = reply.get("nextPageToken")
            if not page:
                return sorted(found, key=lambda b: moment(b["start"]))

    def get(self, booking_id):
        event = self._ask("GET", self._events("/" + quote(booking_id, safe="")))
        return self._decode(event) if event else None

    def between(self, start, end, cancelled=False):
        found = self._list(timeMin=start.isoformat(), timeMax=end.isoformat(), showDeleted="true" if cancelled else "false")
        return [b for b in found if cancelled or b["status"] != "cancelled"]

    def of_customer(self, customer):
        return self._list(privateExtendedProperty="customer=" + customer, showDeleted="true")

    def elsewhere(self, start, end):
        """Busy time in the owner's main calendar: only when, never what."""
        reply = self._ask("POST", "/freeBusy", body={"timeMin": start.isoformat(), "timeMax": end.isoformat(), "items": [{"id": "primary"}]})
        main = (reply or {}).get("calendars", {}).get("primary", {})
        if reply is None or main.get("errors"):
            raise Unavailable("Google Calendar didn't say when you're busy.")
        return [(moment(x["start"].replace("Z", "+00:00")), moment(x["end"].replace("Z", "+00:00"))) for x in main.get("busy", [])]

    def busy(self, start, end, exclude=None):
        return self.elsewhere(start, end) + [(moment(b["start"]), moment(b["end"])) for b in self.between(start, end) if b["id"] != exclude and not b.get("free")]

    def _write(self, booking, send):
        try:
            if send() is None:
                raise Conflict("That booking is gone from Google Calendar.")
        except Unavailable:
            # The answer was lost, not always the change: look before giving up.
            saved = self.get(booking["id"])
            if not saved or not same_booking(saved, booking):
                raise

    def insert(self, booking):
        self._write(booking, lambda: self._ask("POST", self._events(), body=self._encode(booking) | {"id": booking["id"]}))

    def update(self, booking):
        # A patch keeps guests and reminders the owner added in Google.
        self._write(booking, lambda: self._ask("PATCH", self._events("/" + quote(booking["id"], safe="")), body=self._encode(booking), etag=booking.get("etag")))
