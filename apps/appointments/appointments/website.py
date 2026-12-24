"""The local website. It changes bookings through the owner's tools, so the
rules are the same as in chat."""
import http.server
import json
import secrets
from http.cookies import SimpleCookie
from pathlib import Path
from urllib.parse import parse_qs, urlparse

from . import install, notify, settings
from .desk import Desk
from .settings import Invalid
from .terminal import NeedsPerson, Terminal
from .tools import OWNER, Session

WEB = Path(__file__).resolve().parents[1] / "web"
# Everything the page loads. Nothing comes from the internet.
FILES = {"/": ("index.html", "text/html"), "/app.css": ("app.css", "text/css"), "/app.js": ("app.js", "text/javascript"),
         "/ui.js": ("ui.js", "text/javascript"), "/settings.js": ("settings.js", "text/javascript"),
         "/vendor/flatpickr.js": ("vendor/flatpickr.js", "text/javascript"), "/vendor/flatpickr.css": ("vendor/flatpickr.css", "text/css"),
         "/vendor/fullcalendar.js": ("vendor/fullcalendar.js", "text/javascript"),
         "/vendor/onest.woff2": ("vendor/onest.woff2", "font/woff2"), "/vendor/onest-ext.woff2": ("vendor/onest-ext.woff2", "font/woff2")}
COOKIE = "appointments"
POLICY = "default-src 'none'; style-src 'self' 'unsafe-inline'; script-src 'self'; font-src 'self' data:; connect-src 'self'; form-action 'none'; base-uri 'none'; frame-ancestors 'none'"


class Handler(http.server.BaseHTTPRequestHandler):
    token = None
    timeout = 60

    def log_message(self, *_):
        pass

    def _send(self, code, body, kind="application/json", **headers):
        data = body if isinstance(body, bytes) else json.dumps(body, ensure_ascii=False).encode()
        self.send_response(code)
        for name, value in ({"Content-Type": kind + "; charset=utf-8", "Content-Length": str(len(data)), "Cache-Control": "no-store", "X-Content-Type-Options": "nosniff",
                             "Referrer-Policy": "no-referrer", "Content-Security-Policy": POLICY} | {k.replace("_", "-"): v for k, v in headers.items()}).items():
            self.send_header(name, value)
        self.end_headers()
        self.wfile.write(data)

    def _allowed(self, writing=False):
        """This computer's own browser page, opened with the private key."""
        port = self.server.server_port
        hosts = {f"localhost:{port}", f"127.0.0.1:{port}"}
        if self.headers.get("Host") not in hosts:
            return False
        origin = self.headers.get("Origin")
        if (writing or origin) and (origin or "").removeprefix("http://") not in hosts:
            return False
        saved = SimpleCookie(self.headers.get("Cookie") or "").get(COOKIE)
        return bool(saved) and secrets.compare_digest(saved.value, self.token)

    def do_GET(self):
        url = urlparse(self.path)
        query = {k: v[0] for k, v in parse_qs(url.query).items()}
        host = self.headers.get("Host", "")
        if url.path == "/" and secrets.compare_digest(query.get("key", ""), self.token) and host.split(":")[0] in ("localhost", "127.0.0.1"):
            # A page that moves on by itself, not a redirect: browsers keep a Strict
            # cookie back from a redirect that began with a click on another site.
            return self._send(200, b'<!doctype html><meta http-equiv="refresh" content="0;url=/"><title>Appointments</title>', "text/html", Set_Cookie=f"{COOKIE}={self.token}; HttpOnly; SameSite=Strict; Path=/; Max-Age=31536000")
        if not self._allowed():
            return self._send(403, "Open this page with: appointments open".encode(), "text/plain")
        if url.path in FILES:
            name, kind = FILES[url.path]
            return self._send(200, (WEB / name).read_bytes(), kind)
        if url.path == "/api/week":
            return self._reply(lambda: week(query.get("from"), query.get("to")))
        if url.path == "/api/settings":
            return self._reply(all_settings)
        if url.path == "/api/status":
            return self._reply(lambda: {"checks": install.status()})
        self._send(404, {"reason": "Not found"})

    def do_POST(self):
        size = self.headers.get("Content-Length", "")
        if not self._allowed(writing=True):
            return self._send(403, {"reason": "Open this page with: appointments open"})
        if not size.isdigit() or int(size) > 200_000 or not self.headers.get("Content-Type", "").startswith("application/json"):
            return self._send(400, {"reason": "That request isn't valid."})
        try:
            body = json.loads(self.rfile.read(int(size)))
            assert isinstance(body, dict)
        except (ValueError, AssertionError):
            return self._send(400, {"reason": "That request isn't valid."})
        actions = {"/api/do": act, "/api/settings": save_settings, "/api/google": google}
        action = actions.get(urlparse(self.path).path)
        return self._reply(lambda: action(body)) if action else self._send(404, {"reason": "Not found"})

    def _reply(self, work):
        try:
            self._send(200, work())
        except (Invalid, NeedsPerson) as problem:
            self._send(200, {"done": False, "reason": str(problem)})
        except install.SetupProblem as problem:
            self._send(200, {"done": False, "reason": f"{problem} {problem.fix}"})
        except Exception as problem:
            print(type(problem).__name__, problem, flush=True)
            self._send(500, {"done": False, "reason": "Something went wrong. Check the booking before trying again."})


def act(body):
    if body.get("tool") not in OWNER:
        raise Invalid("There's no such action.")
    return Session("owner", chat=False).call(body["tool"], body.get("arguments") or {})


def week(first, last=None):
    desk = Desk()
    with desk.open():
        start = desk.day(first) if first else desk.now().date()
        today = desk.now().date().isoformat()
        now, values = desk.now().astimezone(desk.tz).isoformat(), desk.settings
        reachable = [p["phone"] for p in desk.people.all().values() if p.get("ref") and p.get("phone")]
        name, timezone = values["name"], values["timezone"]
    from datetime import timedelta
    found = act({"tool": "show_bookings", "arguments": {"first_day": start.isoformat(), "last_day": last or (start + timedelta(days=6)).isoformat(), "include_cancelled": True}})
    ahead = act({"tool": "show_bookings", "arguments": {"first_day": today, "last_day": (desk.day(today) + timedelta(days=14)).isoformat()}})["bookings"]
    ids = install.record()
    return found | {"name": name, "timezone": timezone, "today": today, "now": now, "hours": opening(values),
                    "next": [b for b in ahead if not b.get("kind") and b["status"] == "confirmed" and (b.get("day_only") or b["start"] > now)][:8], "reachable": reachable, "messages": notify.recent()[:20], "service": True,
                    "storage": ids.get("storage", "file"), "test_number": ids.get("test_number"), "number": ids.get("number")}


def opening(values):
    """When the business is open, as the calendar shows it."""
    (start, close), spans = values["hours"], []
    begin = start
    for a, b in sorted(values["breaks"]):
        spans.append([begin, a])
        begin = b
    return {"days": values["days"], "open": start, "close": close, "spans": [s for s in [*spans, [begin, close]] if s[0] < s[1]],
            "per_day": values["mode"] == "per-day", "duration": values["duration"]}


def all_settings():
    values = settings.load()
    return {"settings": [{"key": k, "label": spec[0], "group": spec[3], "value": settings.show(k, values[k]), "raw": values[k], "long": isinstance(spec[1], list) and k not in ("days", "hours", "breaks") or k == "about"}
                         for k, spec in settings.SPEC.items()], "test_number": install.record().get("test_number", ""), "storage": install.record().get("storage", "file")}


def save_settings(body):
    if "test_number" in body:
        return {"done": True, "test_number": install.set_test_number(body["test_number"])}
    return Desk().change_settings(body.get("changes"), ask_first=not body.get("sure"))


def google(body):
    from . import keyfile
    try:
        client = keyfile.parse(str(body.get("key", "")))
    except keyfile.BadKey as problem:
        raise Invalid(str(problem)) from None
    install.connect_google(Terminal(interactive=False), client)
    return {"done": True}


def listen(token, port=4680):
    handler = type("Handler", (Handler,), {"token": token})
    for candidate in [*range(port, port + 20), 0]:
        try:
            return http.server.ThreadingHTTPServer(("127.0.0.1", candidate), handler)
        except OSError:
            continue
    raise RuntimeError("No free port for the website")
