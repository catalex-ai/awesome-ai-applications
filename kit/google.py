"""Google Calendar, Gmail and other Google services with the person's own Google key.

  python3 kit/google.py setup KEY.json | status | forget

KEY.json is a "Desktop app" OAuth client from the person's own Google Cloud project. The
sign-in goes to the Keychain. An app lists the scopes it needs in google.json beside kit/:
  {"scopes": ["https://www.googleapis.com/auth/calendar.events"]}
"""
import base64
import hashlib
import http.server
import json
import secrets
import sys
import threading
import time
import webbrowser
from pathlib import Path
from urllib.parse import parse_qs, urlencode, urlparse

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kit import keys, store, web
from kit.mcp import Refused

AUTH, TOKEN, REVOKE = "https://accounts.google.com/o/oauth2/v2/auth", "https://oauth2.googleapis.com/token", "https://oauth2.googleapis.com/revoke"
CALENDAR, GMAIL = "https://www.googleapis.com/calendar/v3", "https://gmail.googleapis.com/gmail/v1/users/me"
AGAIN = "On the Mac, in this agent's folder, run: python3 kit/google.py setup KEY.json"
_access = {"token": None, "until": 0}


def access():
    if time.time() > _access["until"] - 60:
        saved = keys.load("google")
        if not saved:
            raise Refused("Google isn't connected yet. " + AGAIN)
        try:
            reply = web.ask("Google", "POST", TOKEN, form={**saved, "grant_type": "refresh_token"})
        except web.Failed as problem:
            if problem.status in (400, 401):
                raise Refused("Google's sign-in has ended. " + AGAIN) from None
            raise
        _access.update(token=reply["access_token"], until=time.time() + reply.get("expires_in", 3600))
    return _access["token"]


def ask(method, url, query=None, body=None):
    """One Google request, for example ask("GET", CALENDAR + "/calendars/primary/events", {...})."""
    return web.ask("Google", method, url, {"Authorization": "Bearer " + access()}, query, body)


def pages(url, key, query=None, most=500):
    found, page = [], None
    while len(found) < most:
        reply = ask("GET", url, {**(query or {}), "pageToken": page})
        found += reply.get(key, [])
        page = reply.get("nextPageToken")
        if not page:
            break
    return found[:most]


def sign_in(client, scopes, open_page=webbrowser.open, limit=300):
    verifier, expected, answer, done = secrets.token_urlsafe(48), secrets.token_urlsafe(24), {}, threading.Event()

    class Handler(http.server.BaseHTTPRequestHandler):
        def do_GET(self):
            seen = {k: v[0] for k, v in parse_qs(urlparse(self.path).query).items()}
            ours = secrets.compare_digest(seen.get("state", ""), expected)
            self.send_response(200 if ours else 400)
            self.send_header("Content-Type", "text/plain; charset=utf-8")
            self.end_headers()
            self.wfile.write(b"Done. You can close this page." if ours else b"Not a sign-in answer.")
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
        address = AUTH + "?" + urlencode({"client_id": client["client_id"], "redirect_uri": redirect, "response_type": "code", "scope": " ".join(scopes), "state": expected,
                                          "code_challenge": challenge, "code_challenge_method": "S256", "access_type": "offline", "prompt": "consent"})
        print(f"If the browser didn't open, use this link:\n{address}")
        open_page(address)
        if not done.wait(limit) or "code" not in answer:
            raise SystemExit("Google's sign-in wasn't finished.")
        tokens = web.ask("Google", "POST", TOKEN, form={**client, "code": answer["code"], "code_verifier": verifier, "grant_type": "authorization_code", "redirect_uri": redirect})
    finally:
        server.shutdown()
        server.server_close()
    if not tokens.get("refresh_token") or set(scopes) - set(tokens.get("scope", "").split()):
        raise SystemExit("Google didn't give all the access this agent needs. Run it again and tick every box.")
    return {**client, "refresh_token": tokens["refresh_token"]}


def main(argv):
    command = argv[0] if argv else ""
    if command == "setup" and len(argv) == 2:
        content = json.loads(Path(argv[1]).expanduser().read_text()).get("installed")
        if not content:
            raise SystemExit('That key isn\'t for a "Desktop app". Create one of that kind in Google Cloud.')
        scopes = json.loads((store.HOME / "google.json").read_text())["scopes"]
        keys.save("google", sign_in({k: content[k] for k in ("client_id", "client_secret")}, scopes))
        print("Google is connected.")
    elif command == "status":
        print("connected" if keys.load("google") and access() else "not connected")
    elif command == "forget":
        saved = keys.load("google")
        if saved:
            try:
                web.ask("Google", "POST", REVOKE, form={"token": saved["refresh_token"]})
            except Refused:
                pass
            keys.forget("google")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    try:
        main(sys.argv[1:])
    except Refused as problem:
        raise SystemExit(str(problem)) from None
