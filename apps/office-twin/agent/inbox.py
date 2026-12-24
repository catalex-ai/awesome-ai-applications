"""Slack messages for the owner: direct messages to them, mentions of them, and direct messages to the assistant's own app.

Reading uses the owner's Slack for their direct messages only, and the app for the rest.
Everything sent goes out as the app, by direct message, so it never looks like the owner.
"""
import re
import time

from kit import slack, store
from kit.mcp import Refused

import desk

store.tables("CREATE TABLE IF NOT EXISTS seen(channel TEXT PRIMARY KEY, ts TEXT NOT NULL, checked REAL NOT NULL);")
CHATS, THREADS, FIRST, BACK = 40, 20, 86400, 7 * 86400


def safe(text):
    """Plain text for Slack: nothing in it can tag a channel or a person."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def plain(text, names):
    text = re.sub(r"<@(\w+)(?:\|[^>]*)?>", lambda m: "@" + names.get(m[1], "someone"), text or "")
    text = re.sub(r"<(?:#\w+\|)?([^>|]*)(?:\|[^>]*)?>", r"\1", text)
    return text.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&").strip()


def cursor(channel):
    row = store.one("SELECT * FROM seen WHERE channel=?", channel)
    return (row["ts"], row["checked"]) if row else (f"{time.time() - FIRST:.6f}", 0)


def keep(channel, newest, found, names, answered=()):
    """Save the new questions and how far we read, together, so a restart neither repeats nor skips one."""
    new = []
    with store.change() as db:
        for thread in answered:
            desk.close_by_owner(db, channel, thread)
        db.execute("INSERT INTO seen VALUES(?,?,?) ON CONFLICT(channel) DO UPDATE SET ts=excluded.ts, checked=excluded.checked", (channel, newest, time.time()))
        for user, ts, text in found:
            db.execute("INSERT INTO colleagues(ref,name) VALUES(?,?) ON CONFLICT(ref) DO UPDATE SET name=excluded.name", (f"slack:{user}", names[user]))
            person = db.execute("SELECT id FROM colleagues WHERE ref=?", (f"slack:{user}",)).fetchone()["id"]
            done = db.execute("INSERT OR IGNORE INTO questions(colleague,asked,channel,ts,created) VALUES(?,?,?,?,?)",
                              (person, plain(text, names)[:desk.LONG], channel, ts, time.time()))
            if done.rowcount:
                new.append(done.lastrowid)
    return new


def direct(as_user, me, names):
    """Direct messages nobody answered yet. Several in a row from one person are one question."""
    chats = [c for c in slack.pages("conversations.list", "channels", 5000, types="im", as_user=as_user) if c.get("user") in names and c["user"] != me]
    new = []
    for chat in sorted(chats, key=lambda c: cursor(c["id"])[1])[:CHATS]:
        channel, after = chat["id"], cursor(chat["id"])[0]
        waiting, newest, answered = [], after, []
        for m in sorted(slack.pages("conversations.history", "messages", 200, as_user=as_user, channel=channel, oldest=after), key=lambda m: float(m["ts"])):
            if float(m["ts"]) <= float(after):
                continue
            newest = m["ts"]
            if as_user and m.get("user") == me:
                waiting, answered = [], [None]
            elif m.get("user") == chat["user"] and not m.get("bot_id") and m.get("text") and m.get("subtype") in (None, "file_share"):
                waiting.append(m)
        found = [(chat["user"], waiting[-1]["ts"], "\n".join(m["text"] for m in waiting))] if waiting else []
        new += keep(channel, newest, found, names, answered)
    return new


def mentions(me, names):
    new, tag = [], f"<@{me}"
    for channel in slack.pages("conversations.list", "channels", 5000, types="public_channel,private_channel", exclude_archived=True):
        if not channel.get("is_member"):
            continue
        after = cursor(channel["id"])[0]
        roots = slack.pages("conversations.history", "messages", 1000, channel=channel["id"], oldest=f"{time.time() - BACK:.6f}")
        newest, found, answered = max([after, *(m["ts"] for m in roots)], key=float), [], []
        moved = sorted((m for m in roots if float(m.get("latest_reply") or 0) > float(after)), key=lambda m: float(m["latest_reply"]))
        if len(moved) > THREADS:  # the rest next time
            newest = moved[THREADS - 1]["latest_reply"]
        elif moved:
            newest = max(newest, moved[-1]["latest_reply"], key=float)
        threads = {m["ts"]: slack.replies(channel["id"], m["ts"]) for m in moved[:THREADS]}
        for root in roots:
            answers = threads.get(root["ts"], [])
            mine = max([float(m["ts"]) for m in answers if m.get("user") == me], default=0)
            for m in [root, *answers]:
                if tag in (m.get("text") or "") and m.get("user") in names and m["user"] != me:
                    if mine > float(m["ts"]):
                        answered.append(m["ts"])
                    elif float(m["ts"]) > float(after):
                        found.append((m["user"], m["ts"], m["text"]))
        new += keep(channel["id"], newest, found, names, answered)
    return new


def check():
    """Read what is new. Returns the numbers of new questions."""
    me = store.setting("slack_user_id")
    if not me:
        raise Refused("Slack isn't connected yet. On the Mac, in this agent's folder, run: python3 kit/slack.py setup")
    names = slack.people()
    return direct(True, me, names) + direct(False, me, names) + mentions(me, names)


def send(person, text):
    """A direct message from the app. Returns whether Slack confirmed it; Refused means it certainly didn't go."""
    try:
        slack.post(person["ref"].split(":", 1)[1], safe(text))
        return True
    except Refused as why:
        if getattr(why, "status", 0) >= 500 or "can't be reached" in str(why):
            return False
        raise
