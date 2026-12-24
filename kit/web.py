"""JSON over HTTPS, with failures in plain words. Never repeats a request that changes something."""
import json
import time
import urllib.error
import urllib.request
from urllib.parse import urlencode

from .mcp import Refused

LIMIT = 20_000_000


class Failed(Refused):
    """status is the HTTP answer; 0 means no answer, so a change may or may not have happened."""

    def __init__(self, text, status=0):
        super().__init__(text)
        self.status = status


class _Stay(urllib.request.HTTPRedirectHandler):
    def redirect_request(self, *_):
        return None  # a redirect could carry a token to another site


def ask(service, method, url, headers=None, query=None, body=None, form=None, raw=False):
    if query:
        url += "?" + urlencode({k: v for k, v in query.items() if v is not None}, doseq=True)
    if not url.startswith("https://"):
        raise Failed(f"{service} needs a secure address.")
    headers, data = dict(headers or {}), None
    if body is not None:
        data, headers["Content-Type"] = json.dumps(body).encode(), "application/json; charset=utf-8"
    if form is not None:
        data, headers["Content-Type"] = urlencode(form).encode(), "application/x-www-form-urlencoded"
    for attempt in range(3):
        try:
            with urllib.request.build_opener(_Stay).open(urllib.request.Request(url, data, headers, method=method), timeout=30) as reply:
                content = reply.read(LIMIT + 1)
            if len(content) > LIMIT:
                raise Failed(f"{service} sent more than I can read.")
            return content if raw else json.loads(content or b"{}")
        except urllib.error.HTTPError as problem:
            wait = problem.headers.get("Retry-After", "") if problem.headers else ""
            if problem.code == 429 and attempt < 2 and wait.isdigit() and int(wait) <= 20:
                time.sleep(int(wait))  # refused before it did anything, so asking again is safe
                continue
            if method == "GET" and problem.code >= 500 and attempt < 2:
                time.sleep(1 + attempt)
                continue
            raise Failed(f"{service} refused that ({problem.code}).", problem.code) from None
        except (OSError, ValueError):
            if method == "GET" and attempt < 2:
                time.sleep(1 + attempt)
                continue
            raise Failed(f"{service} can't be reached right now.") from None
