"""The key a person downloads from Google's own setup page: watch Downloads and
accept a file dragged into the terminal, whichever comes first."""
import json
import os
import re
import select
import shlex
import stat
import sys
import time
from pathlib import Path
from urllib.parse import unquote, urlparse

SETUP_PAGE = "https://console.cloud.google.com/auth/overview/personal?apis=ws,wsmcp,tasksmcp&clientType=desktop&isAgent=true"
AUTH_URI, TOKEN_URI = "https://accounts.google.com/o/oauth2/auth", "https://oauth2.googleapis.com/token"


class BadKey(ValueError):
    """Not the file Google gives; the message says why."""


def downloads():
    return Path.home() / "Downloads"


def parse(raw):
    """client ID and secret from the file's text."""
    if len(raw) > 100_000:
        raise BadKey("That file is too large to be the Google key.")
    try:
        client = json.loads(raw)["installed"]
        client_id, secret = client["client_id"], client["client_secret"]
    except (ValueError, KeyError, TypeError):
        raise BadKey("That isn't the key file from Google's setup page. Its name starts with client_secret.") from None
    if (client.get("auth_uri") not in (AUTH_URI, AUTH_URI + "/v2", "https://accounts.google.com/o/oauth2/v2/auth") or client.get("token_uri") != TOKEN_URI
            or not re.fullmatch(r"[\w.-]+\.apps\.googleusercontent\.com", str(client_id)) or not re.fullmatch(r"[\w-]{10,200}", str(secret))):
        raise BadKey("That key doesn't point to Google, so I won't use it.")
    return {"client_id": client_id, "client_secret": secret}


def load(path):
    try:
        info = os.lstat(path)
        if not stat.S_ISREG(info.st_mode):
            raise BadKey("That isn't a file.")
        if info.st_size > 100_000:
            raise BadKey("That file is too large to be the Google key.")
        return parse(Path(path).read_text(encoding="utf8"))
    except (OSError, UnicodeDecodeError):
        raise BadKey("I couldn't read that file.") from None


def dropped(text):
    """The path a terminal types when a file is dragged in: quoted, with escaped
    spaces, or a file:// address."""
    text = text.strip()
    if text.startswith("file://"):
        return Path(unquote(urlparse(text).path))
    if Path(text).expanduser().exists():
        return Path(text).expanduser()
    try:
        parts = shlex.split(text)
    except ValueError:
        parts = [text]
    return Path(parts[0] if len(parts) == 1 else text).expanduser()


def newest(since, seen=(), folder=None):
    """A key downloaded after `since`, as (when, size, path). One already tried
    counts again once it changes: it may have been read half written."""
    try:
        found = [(s.st_mtime, s.st_size, p) for p in (folder or downloads()).glob("client_secret*.json") for s in [p.lstat()]]
    except OSError:  # macOS may refuse Downloads; dragging still works
        return None
    fresh = sorted(f for f in found if f[0] >= since and f[1] and f not in seen)
    return fresh[-1] if fresh else None


def wait(since, say=print, source=None, folder=None, every=2, limit=1800):
    """(client, path or None when it was dragged), or None when skipped."""
    source, tried, end, typed = (source or sys.stdin).fileno(), set(), time.monotonic() + limit, b""
    watching = True
    while time.monotonic() < end:
        found = newest(since, tried, folder)
        if found:
            try:
                return load(found[2]), found[2]
            except BadKey as problem:
                tried.add(found)
                say(f"  I found {found[2].name}, but: {problem} Still waiting.")
        if b"\n" not in typed:
            if not watching:
                time.sleep(every)
            elif select.select([source], [], [], every)[0]:
                more = os.read(source, 4096)
                watching, typed = bool(more), typed + (more or b"\n" * bool(typed))
        if b"\n" not in typed:
            continue
        line, typed = typed.split(b"\n", 1)
        line = line.decode(errors="replace").strip()
        if line.lower() == "skip":
            return None
        if line:
            try:
                return load(dropped(line)), None
            except BadKey as problem:
                say(f"  {problem} Drag the file here again, or type skip.")
    say("  I stopped waiting for the key.")
    return None
