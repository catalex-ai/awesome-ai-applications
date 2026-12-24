"""Folders and Slack channels the brain reads, and keeping up with them.

Each source sits on one shelf, "private" or "shared". An update adds what is new, replaces
what changed and removes what was deleted. If a source can't be read, nothing is removed.
"""
import contextlib
import fcntl
import html
import json
import os
import re
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import quote

import readers
from kit import library, slack, store
from kit.mcp import Refused

store.tables("""
CREATE TABLE IF NOT EXISTS sources(
  id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, place TEXT NOT NULL UNIQUE, name TEXT NOT NULL, shelf TEXT NOT NULL,
  weblink TEXT NOT NULL DEFAULT '', checked REAL NOT NULL DEFAULT 0, good REAL NOT NULL DEFAULT 0, problem TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS items(source INTEGER NOT NULL, name TEXT NOT NULL, stamp TEXT NOT NULL, note TEXT NOT NULL DEFAULT '', PRIMARY KEY(source, name));
""")
MOST_FILES, MOST_MESSAGES, THREADS, WINDOW = 5000, 5000, 40, 90 * 86400
FRESH = {"folder": 10 * 60, "slack": 60 * 60}  # seconds before a question reads the source again
SKIP = {"node_modules", "__pycache__", "venv", "Library"}


@contextlib.contextmanager
def alone(wait=True):
    """One update at a time across all chats, so a source can't move shelf half way through."""
    (store.HOME / "data").mkdir(mode=0o700, parents=True, exist_ok=True)
    with open(store.HOME / "data/update.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | (0 if wait else fcntl.LOCK_NB))
        except OSError:
            yield False
            return
        yield True


def get(number):
    row = store.one("SELECT * FROM sources WHERE id=?", number)
    if not row:
        raise Refused(f"There is no source {number}.")
    return row


# --- Adding and removing

def folder_place(where):
    path = Path(where).expanduser()
    if not path.is_absolute() or not path.is_dir():
        raise Refused(f"I can't find a folder at {where}. Give its full path on the Mac.")
    path = path.resolve()
    home, own = Path.home().resolve(), store.HOME.resolve()
    if path in (home, *home.parents) or path == own or own in path.parents or path in own.parents:
        raise Refused("That folder holds far more than documents. Choose a smaller one.")
    if any(part.startswith(".") for part in path.parts) or home / "Library" in (path, *path.parents):
        raise Refused("I don't read hidden or system folders.")
    for other in store.rows("SELECT * FROM sources WHERE kind='folder'"):
        there = Path(other["place"])
        if path == there or there in path.parents or path in there.parents:
            raise Refused(f"That overlaps source {other['id']}, {other['name']}. A document can only be on one shelf.")
    return str(path), path.name


def slack_place(where):
    wanted = where.strip().lstrip("#").lower()
    for channel in slack.pages("conversations.list", "channels", 5000, types="public_channel,private_channel", exclude_archived=True):
        if wanted in (channel["name"].lower(), channel["id"].lower()):
            if not channel.get("is_member"):
                raise Refused(f"Invite the Slack app to #{channel['name']} first: type /invite there and pick it.")
            return channel["id"], "#" + channel["name"]
    raise Refused(f"I can't see a Slack channel called #{wanted}. If it's private, invite the Slack app there first.")


def add(kind, where, shelf, weblink):
    if weblink and not re.match(r"https://[^\s]+$", weblink):
        raise Refused("The web address has to start with https://")
    with alone():
        place, name = folder_place(where) if kind == "folder" else slack_place(where)
        if store.one("SELECT 1 FROM sources WHERE place=?", place):
            raise Refused(f"I already read {name}.")
        with store.change() as db:
            return db.execute("INSERT INTO sources(kind,place,name,shelf,weblink) VALUES(?,?,?,?,?)", (kind, place, name, shelf, weblink.rstrip("/"))).lastrowid


def key(source, name):
    return f"{source['id']}/{name}"


def drop(number):
    with alone():
        source = get(number)
        for item in store.rows("SELECT name FROM items WHERE source=?", number):
            library.remove(source["shelf"], key(source, item["name"]))
        with store.change() as db:
            db.execute("DELETE FROM items WHERE source=?", (number,))
            db.execute("DELETE FROM sources WHERE id=?", (number,))
    return source


def move(number, shelf):
    with alone():
        source, start = get(number), f"{number}/"
        with store.change() as db:  # all of it moves, or none
            db.execute("UPDATE kit_docs SET shelf=? WHERE shelf=? AND substr(source,1,?)=?", (shelf, source["shelf"], len(start), start))
            db.execute("UPDATE sources SET shelf=? WHERE id=?", (shelf, number))
    return source


# --- Reading. Each reader returns what changed: [(what happened, document name)], and notes

def remember(source, name, stamp, note=""):
    with store.change() as db:
        db.execute("INSERT INTO items VALUES(?,?,?,?) ON CONFLICT(source,name) DO UPDATE SET stamp=excluded.stamp, note=excluded.note", (source["id"], name, stamp, note))


def forget(source, name):
    library.remove(source["shelf"], key(source, name))
    with store.change() as db:
        db.execute("DELETE FROM items WHERE source=? AND name=?", (source["id"], name))


def files_in(root):
    """(files by name, whether every folder could be opened)"""
    found, closed = {}, []
    for folder, dirs, names in os.walk(root, onerror=closed.append):  # links to other places are not followed
        dirs[:] = sorted(d for d in dirs if not d.startswith(".") and d not in SKIP)
        for name in sorted(names):
            path = Path(folder) / name
            if not name.startswith((".", "~$")) and not path.is_symlink() and path.is_file():
                found[path.relative_to(root).as_posix()] = path
    return found, not closed


def read_folder(source, seconds):
    end, left = time.time() + seconds, 0
    root = Path(source["place"])
    if not root.is_dir():
        raise Refused("the folder isn't there right now")
    known = {r["name"]: r["stamp"] for r in store.rows("SELECT * FROM items WHERE source=?", source["id"])}
    found, complete = files_in(root)
    changes, notes = [], []
    if known and not found:
        raise Refused("the folder is empty or closed to me, so I kept what I knew. If that's right, remove the source")
    if len(found) > MOST_FILES:
        notes.append(f"It holds {len(found)} files; I read the first {MOST_FILES}.")
    for name, path in list(found.items())[:MOST_FILES]:
        try:
            info = path.stat()
            stamp = f"{info.st_size}-{info.st_mtime_ns}"
            if known.get(name) == stamp:
                continue
            if time.time() > end:
                left += 1
                continue
            if path.suffix.lower() not in readers.KINDS:
                raise Refused(f"I can't read {path.suffix.lower() or 'files without an ending'}")
            link = f"{source['weblink']}/{quote(name)}" if source["weblink"] else path.as_uri()
            state = library.put(source["shelf"], key(source, name), name, readers.read(path), link, f"{datetime.fromtimestamp(info.st_mtime):%Y-%m-%d}")
        except Refused as why:
            library.remove(source["shelf"], key(source, name))  # what it said before is no longer what it says
            remember(source, name, stamp, str(why).rstrip("."))
            continue
        except OSError:
            notes.append(f"{name} couldn't be opened just now.")
            continue
        remember(source, name, stamp)
        if state != "same":
            changes.append((state, name))
    if complete:
        for name in set(known) - set(found):
            forget(source, name)
            changes.append(("removed", name))
    if left:
        notes.append(f"{left} files are still to be read. The next update continues.")
    if not complete:
        notes.append("Some folders inside are closed to me.")
    return changes, notes


def plain(text, names):
    text = re.sub(r"<@(\w+)(?:\|[^>]*)?>", lambda m: "@" + names.get(m[1], "someone"), text or "")
    text = re.sub(r"<#\w+\|([^>]*)>", r"#\1", text)
    text = re.sub(r"<((?:https?|mailto):[^|>]+)(?:\|([^>]*))?>", lambda m: f"{m[2]} ({m[1]})" if m[2] else m[1], text)
    return html.unescape(text)


def read_slack(source, seconds):
    channel, now = source["place"], time.time()
    end = now + seconds
    known = {r["name"]: r["stamp"] for r in store.rows("SELECT * FROM items WHERE source=?", source["id"])}
    names, home = slack.people(), slack.call("auth.test")["url"].rstrip("/")
    oldest = now - WINDOW
    messages = slack.pages("conversations.history", "messages", MOST_MESSAGES, channel=channel, oldest=f"{oldest:.6f}")
    if len(messages) >= MOST_MESSAGES:
        oldest = min(float(m["ts"]) for m in messages)
    changes, notes, left, seen, asked = [], [], 0, set(), 0

    def said(message):
        when = datetime.fromtimestamp(float(message["ts"]))
        return f"{names.get(message.get('user'), message.get('username') or 'Someone')}, {when:%Y-%m-%d %H:%M}: {plain(message.get('text'), names)}"

    for message in sorted(messages, key=lambda m: -float(m["ts"])):
        ts, answers = message["ts"], message.get("reply_count", 0)
        if message.get("subtype") not in (None, "bot_message", "file_share", "me_message", "thread_broadcast") or not (message.get("text") or answers):
            continue
        seen.add(ts)
        stamp = json.dumps([(message.get("edited") or {}).get("ts"), answers, message.get("latest_reply"), message.get("text")])
        if known.get(ts) == stamp:
            continue
        thread = []
        if answers:
            if asked == THREADS or time.time() > end:
                left += 1
                continue
            asked += 1
            thread = slack.replies(channel, ts)
        text = "\n".join(map(said, [message, *thread]))
        last = max([ts, *(m["ts"] for m in thread)], key=float)
        title = f"{source['name']}: {' '.join(plain(message.get('text'), names).split())[:70]}"
        state = library.put(source["shelf"], key(source, ts), title, text, f"{home}/archives/{channel}/p{ts.replace('.', '')}", f"{datetime.fromtimestamp(float(last)):%Y-%m-%d}")
        remember(source, ts, stamp)
        if state != "same":
            changes.append((state, title))
    for ts in set(known) - seen:
        if float(ts) > oldest:  # older ones are out of view, not deleted
            forget(source, ts)
            changes.append(("removed", f"a message in {source['name']}"))
    if left:
        notes.append(f"{left} threads are still to be read. The next update continues.")
    return changes, notes


READ = {"folder": read_folder, "slack": read_slack}


def update(only_old=False, seconds=45):
    """Read the sources again. Returns [(source, changes, notes)]; a problem is kept with its source."""
    done = []
    with alone(wait=not only_old) as mine:
        for source in store.rows("SELECT * FROM sources ORDER BY id") if mine else []:
            now = time.time()
            if only_old and now - source["checked"] < FRESH[source["kind"]]:
                continue
            problem, changes, notes = "", [], []
            try:
                changes, notes = READ[source["kind"]](source, seconds)
            except Refused as why:
                problem = str(why).rstrip(".")
            except (OSError, KeyError, ValueError) as why:
                problem = f"it couldn't be read ({type(why).__name__})"
            with store.change() as db:
                db.execute("UPDATE sources SET checked=?, problem=?, good=CASE WHEN ?='' THEN ? ELSE good END WHERE id=?", (now, problem, problem, now, source["id"]))
            done.append((source, changes, [*notes, *([f"Problem: {problem}."] if problem else [])]))
    return done
