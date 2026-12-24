"""Messages to colleagues through Slack: each one sent once, and the replies to it.

A message is written down under a key before it goes out. If the Mac stops half way, the
next try first looks in Slack for the message, and sends it only if it isn't there.
Slack keeps the replies, so reading them again picks up late ones, edits and deletions.
"""
import html
import re
import time

from kit import people, slack, store, web
from kit.mcp import Refused

store.tables("""
CREATE TABLE IF NOT EXISTS sent(
  id INTEGER PRIMARY KEY, key TEXT NOT NULL UNIQUE, person TEXT NOT NULL, text TEXT NOT NULL, first REAL NOT NULL, claimed REAL NOT NULL,
  channel TEXT, ts TEXT);
CREATE TABLE IF NOT EXISTS replies(
  id INTEGER PRIMARY KEY, channel TEXT NOT NULL, ts TEXT NOT NULL, sent INTEGER NOT NULL REFERENCES sent(id) ON DELETE CASCADE,
  text TEXT NOT NULL, changed REAL NOT NULL, UNIQUE(channel, ts));
""")
LEASE = 120  # seconds one try may take before another may step in
OURS = (None, "file_share", "thread_broadcast", "me_message")


class Unsure(Refused):
    """Slack may or may not have taken a channel message."""


def by_hand():
    """Refuse during a scheduled run, where what colleagues wrote is in view and the owner isn't there to agree."""
    if people._acting:
        raise Refused("That needs the owner's own message. It can't be done in a scheduled run.")


def plain(text):
    """Slack's markup as ordinary text."""
    text = re.sub(r"<([^<>|]+)\|([^<>]+)>", lambda m: m[2] if m[1][0] in "@#!" or m[1].endswith(m[2]) else f"{m[2]} ({m[1]})", text or "")
    text = re.sub(r"<!(\w+)[^<>]*>", r"@\1", text)
    text = re.sub(r"<@\w+>", "@someone", text)
    return html.unescape(re.sub(r"<([^<>]+)>", r"\1", text)).strip()


def safe(text):
    """Text that can't tag people or hide a link when it is posted."""
    return html.escape(text, quote=False)


def same(a, b):
    return re.sub(r"\W+", "", plain(a)) == re.sub(r"\W+", "", plain(b))


def send(key, to, text, thread=None):
    """Send once per key. `to` is a person's or a channel's Slack ID. Returns the row of the message."""
    now = time.time()
    with store.change() as db:
        row = db.execute("SELECT * FROM sent WHERE key=?", (key,)).fetchone()
        if row and row["ts"]:
            return row
        if row and now - row["claimed"] < LEASE:
            raise Refused("That message is being sent right now. Look again in two minutes.")
        if row:
            db.execute("UPDATE sent SET claimed=? WHERE key=?", (now, key))
        else:
            db.execute("INSERT INTO sent(key,person,text,first,claimed) VALUES(?,?,?,?,?)", (key, to, text, now, now))
    direct, text = to[0] in "UW", row["text"] if row else text
    try:
        if direct:
            channel = slack.call("conversations.open", users=to)["channel"]["id"]
            ts = next((m["ts"] for m in slack.history(channel, f"{row['first'] - 60:.6f}") if m.get("bot_id") and same(m.get("text"), text)), None) if row else None
            if not ts:
                channel, ts = slack.post(channel, text)
        elif row:
            raise Unsure("I can't tell whether that message reached the channel.")
        else:
            channel, ts = slack.post(to, text, thread)
    except Refused as problem:
        lost = isinstance(problem, web.Failed) and (not problem.status or problem.status >= 500)  # no clear answer
        with store.change() as db:
            if direct or lost:
                db.execute("UPDATE sent SET claimed=0 WHERE key=?", (key,))  # the next try looks first
            elif not isinstance(problem, Unsure):
                db.execute("DELETE FROM sent WHERE key=?", (key,))  # Slack said no, so it isn't there
        if lost and not direct:
            raise Unsure("Slack didn't answer, so I can't tell whether that message reached the channel.") from None
        raise
    with store.change() as db:
        db.execute("UPDATE sent SET channel=?, ts=? WHERE key=?", (channel, ts, key))
    return store.one("SELECT * FROM sent WHERE key=?", key)


def read(rows):
    """Fetch what people answered to these messages. Returns {person: problem} for those Slack wouldn't show."""
    first, problems = {}, {}
    for row in rows:
        if row["ts"] and row["person"][0] in "UW":
            old = first.get(row["channel"])
            first[row["channel"]] = row if not old or float(row["ts"]) < float(old["ts"]) else old
    for channel, start in first.items():
        try:
            found = {}
            for message in slack.history(channel, f"{float(start['ts']) - 0.001:.6f}"):
                found.setdefault(message["ts"], (message, message["ts"]))
                if message.get("reply_count"):
                    for reply in slack.replies(channel, message["ts"]):
                        found[reply["ts"]] = (reply, message["ts"])
        except Refused as problem:
            problems[start["person"]] = str(problem)
            continue
        keep(channel, start, found)
    return problems


def keep(channel, start, found):
    ours, now, seen = store.rows("SELECT id, ts FROM sent WHERE channel=? AND ts IS NOT NULL", channel), time.time(), set()
    with store.change() as db:
        for ts, (message, anchor) in found.items():
            if message.get("user") != start["person"] or message.get("bot_id") or message.get("subtype") not in OURS:
                continue
            text = plain(message.get("text"))
            text = "\n".join(filter(None, [text, *(f"[sent a file I can't open: {f.get('name', 'file')}]" for f in message.get("files") or [])]))
            before = [s for s in ours if float(s["ts"]) <= float(anchor)]
            if not text or not before:
                continue
            seen.add(ts)
            db.execute("""INSERT INTO replies(channel,ts,sent,text,changed) VALUES(?,?,?,?,?) ON CONFLICT(channel,ts)
                          DO UPDATE SET text=excluded.text, changed=excluded.changed WHERE text<>excluded.text""",
                       (channel, ts, max(before, key=lambda s: float(s["ts"]))["id"], text[:6000], now))
        if len(found) < 1000:  # everything was read, so what is missing was deleted
            for old in db.execute("SELECT id, ts FROM replies WHERE channel=?", (channel,)).fetchall():
                if float(old["ts"]) >= float(start["ts"]) and old["ts"] not in seen:
                    db.execute("DELETE FROM replies WHERE id=?", (old["id"],))


def find_people(wanted):
    """{Slack ID: name} for the names given. Refuses with the choices when a name fits nobody or several people."""
    everyone, found, problems = {}, {}, []
    for user in slack.pages("users.list", "members", 5000):
        profile = user.get("profile") or {}
        if not (user.get("deleted") or user.get("is_bot") or user["id"] == "USLACKBOT"):
            everyone[user["id"]] = [n for n in (user.get("real_name") or profile.get("real_name"), profile.get("display_name"), user.get("name")) if n]
    for name in wanted:
        words = name.strip().lstrip("@").casefold()
        exact = [i for i, names in everyone.items() if i.casefold() == words or words in [n.casefold() for n in names]]
        near = exact or [i for i, names in everyone.items() if words and any(
            all(any(part.startswith(w) for part in n.casefold().split()) for w in words.split()) for n in names)]
        if len(near) == 1:
            found[near[0]] = everyone[near[0]][0]
        else:
            problems.append(f"{name} could be " + " or ".join(f"{everyone[i][0]} ({i})" for i in near[:6]) if near else f"I can't find {name} in Slack")
    if problems:
        raise Refused(". ".join(problems) + ". Ask which person is meant; a Slack member ID works too.")
    return found


def find_channel(name):
    """(ID, name) of a channel the Slack app has been invited to."""
    wanted = name.strip().lstrip("#").casefold()
    for channel in slack.pages("conversations.list", "channels", 10000, types="public_channel,private_channel", exclude_archived=True):
        if wanted in (channel["name"].casefold(), channel["id"].casefold()):
            if not channel.get("is_member"):
                raise Refused(f"The Slack app isn't in #{channel['name']} yet. Invite it there with /invite, then try again.")
            return channel["id"], channel["name"]
    raise Refused(f"I can't see a channel called {name}. If it is private, invite the Slack app there first.")


def grounded(line, source, who):
    """Refuse numbers and links that aren't in what the person wrote."""
    have = source.casefold().replace(",", "")
    for fact in re.findall(r"https?://\S+|\d+(?:[.:/]\d+)*", line.replace(",", "")):
        if not re.search(r"(?<!\d)" + re.escape(fact.rstrip(".)").casefold()) + r"(?!\d)", have):
            raise Refused(f"{fact} isn't in what {who} wrote. Keep to their own words and numbers.")
