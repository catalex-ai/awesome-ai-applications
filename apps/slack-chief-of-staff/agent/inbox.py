"""The owner's Slack, read with the owner's own token: open conversations, chosen channels and search.

Only what a conversation is and whether it is done is kept, with its last message. Everything else is read again when needed.
"""
import re
import time
from datetime import datetime, timedelta

from kit import clock, slack, store
from kit.mcp import Refused

store.tables("""
CREATE TABLE IF NOT EXISTS talks(
  id INTEGER PRIMARY KEY AUTOINCREMENT, channel TEXT NOT NULL, thread TEXT NOT NULL, place TEXT NOT NULL, who TEXT NOT NULL, text TEXT NOT NULL,
  link TEXT NOT NULL, ts TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'open', UNIQUE(channel, thread));
CREATE TABLE IF NOT EXISTS watched(channel TEXT PRIMARY KEY, name TEXT NOT NULL);
""")
READS, SHOWN = 40, 400  # conversations opened per look, letters shown per message
_names = {"at": 0, "all": {}}


def me():
    found = store.setting("slack_user_id")
    if not found:
        raise Refused("Slack isn't connected yet. On the Mac, in this agent's folder, run: python3 kit/slack.py setup")
    return found


def names():
    if time.time() - _names["at"] > 600:
        _names["all"] = {u["id"]: (u.get("profile") or {}).get("display_name") or u.get("real_name") or u.get("name") or "someone"
                         for u in slack.pages("users.list", "members", 5000, as_user=True) if not u.get("deleted")}
        _names["at"] = time.time()
    return _names["all"]


def plain(text):
    text = re.sub(r"<@(\w+)(?:\|[^>]*)?>", lambda m: "@" + names().get(m[1], "someone"), text or "")
    text = re.sub(r"<#\w+\|([^>]*)>", r"#\1", text)
    text = re.sub(r"<([^>|]*)(?:\|([^>]*))?>", lambda m: f"{m[2]} ({m[1]})" if m[2] else m[1], text)
    return text.replace("&lt;", "<").replace("&gt;", ">").replace("&amp;", "&").strip()


def short(text, most=SHOWN):
    text = " ".join(plain(text).split())
    return text if len(text) <= most else text[:most] + "..."


def when(ts):
    return f"{datetime.fromtimestamp(float(ts), clock.zone(clock.local_zone())):%a %Y-%m-%d %H:%M}"


def who(message):
    return names().get(message.get("user")) or message.get("username") or "someone"


def written(message):
    """Something a person or app said, not a notice that somebody joined."""
    return bool(message.get("text")) and message.get("subtype") in (None, "file_share", "thread_broadcast", "me_message", "bot_message")


def search(query, since=None, most=60):
    """Newest first. since: a time; Slack only filters by day, so the rest is done here."""
    if since:
        query += f" after:{datetime.fromtimestamp(since) - timedelta(days=1):%Y-%m-%d}"
    found, page = [], 1
    while len(found) < most:
        part = slack.call("search.messages", as_user=True, query=query, sort="timestamp", sort_dir="desc", count=100, page=page)["messages"]
        matches = part.get("matches") or []
        found += [m for m in matches if not since or float(m["ts"]) >= since]
        if not matches or page >= (part.get("paging") or {}).get("pages", 1) or page == 3:
            break
        page += 1
    return found[:most]


def place(match):
    channel = match["channel"]
    if channel.get("is_im"):
        return "direct message"
    return "group message" if channel.get("is_mpim") else f"#{channel.get('name')}"


def address(link):
    """(channel, message ts, thread ts or "") from a Slack link."""
    found = re.match(r"https://[\w.-]+/archives/(\w+)/p(\d{10})(\d{6})(?:\?(?:.*&)?thread_ts=(\d+\.\d+))?", link)
    return (found[1], f"{found[2]}.{found[3]}", found[4] or "") if found else (None, "", "")


def conversation(channel, thread, since=0):
    """What was said, oldest first: a thread, or a direct chat when thread is empty."""
    if thread:
        found = slack.pages("conversations.replies", "messages", 400, as_user=True, channel=channel, ts=thread)
    else:
        found = slack.pages("conversations.history", "messages", 200, as_user=True, channel=channel, oldest=f"{since:.6f}")
    return sorted((m for m in found if written(m)), key=lambda m: float(m["ts"]))


def look(days):
    """Bring the list of open conversations up to date. Returns how many could not be opened this time."""
    mine, since = me(), time.time() - days * 86400
    wanted = {}
    for match in search("to:me", since, 200):  # direct messages to the owner
        channel = match["channel"]
        if channel.get("is_im") or channel.get("is_mpim"):
            wanted.setdefault((channel["id"], ""), match)
    for query in (f"<@{mine}>", "from:me"):  # mentions, then threads the owner wrote in
        for match in search(query, since, 100):
            if match["channel"].get("is_im"):
                continue
            _, ts, thread = address(match["permalink"])
            wanted.setdefault((match["channel"]["id"], thread or ts or match["ts"]), match)
    for row in store.rows("SELECT * FROM talks WHERE state!='done'"):  # still open from before
        wanted.setdefault((row["channel"], row["thread"]), None)
    todo, missed = list(wanted.items()), 0
    for n, ((channel, thread), match) in enumerate(todo[:READS]):
        old = store.one("SELECT * FROM talks WHERE channel=? AND thread=?", channel, thread)
        start = min(since, float(old["ts"]) - 1) if old else since
        try:
            talk = conversation(channel, thread, start)
        except Refused as why:
            missed += 1
            if getattr(why, "status", 0) == 429:  # Slack wants a pause, so the rest waits for next time
                missed += min(len(todo), READS) - n - 1
                break
            continue
        said = [i for i, m in enumerate(talk) if m.get("user") == mine]
        news = [m for m in talk[(said[-1] + 1 if said else 0):] if m.get("user") != mine]
        if thread and not said:  # only a mention brought the owner in, so begin there
            first = next((i for i, m in enumerate(news) if f"<@{mine}" in (m.get("text") or "")), None)
            news = news[first:] if first is not None else []
        with store.change() as db:
            if not news:
                db.execute("UPDATE talks SET state='done' WHERE channel=? AND thread=?", (channel, thread))
                continue
            last, text = news[-1], "\n".join(f"{who(m)}: {short(m['text'])}" for m in news[-4:])
            where, link = (place(match), match["permalink"]) if match else (old["place"], old["link"])
            db.execute("""INSERT INTO talks(channel,thread,place,who,text,link,ts) VALUES(?,?,?,?,?,?,?) ON CONFLICT(channel,thread) DO UPDATE SET
                state=CASE WHEN excluded.ts=ts THEN state ELSE 'open' END, place=excluded.place, who=excluded.who, text=excluded.text, link=excluded.link, ts=excluded.ts""",
                       (channel, thread, where, who(last), text, link, last["ts"]))
    return missed + max(0, len(todo) - READS)


def talk(number):
    row = store.one("SELECT * FROM talks WHERE id=?", number)
    if not row:
        raise Refused(f"There is no conversation {number}.")
    return row


def channels():
    return slack.pages("conversations.list", "channels", 5000, as_user=True, types="public_channel,private_channel", exclude_archived=True)


def channel(name):
    wanted = name.strip().lstrip("#").lower()
    found = next((c for c in channels() if wanted in (c["name"].lower(), c["id"].lower())), None)
    if not found:
        raise Refused(f"I can't see a channel called #{wanted}.")
    return found


def person(name):
    """(id, name) of one person. A first name that fits several people is never guessed; @handle is exact."""
    wanted, handle = name.strip().lstrip("@").lower(), name.strip().startswith("@")
    people = slack.pages("users.list", "members", 5000, as_user=True)
    alive = [u for u in people if not (u.get("deleted") or u.get("is_bot") or u["id"] == "USLACKBOT")]

    def called(user):
        profile = user.get("profile") or {}
        return {str(v).lower() for v in (user.get("name"), user.get("real_name"), profile.get("display_name"), profile.get("real_name")) if v}
    if handle:
        exact = [u for u in alive if u.get("name", "").lower() == wanted]
    else:
        exact = [u for u in alive if wanted in called(u) or any(wanted in n.split() for n in called(u))]
    if len(exact) != 1:
        options = ", ".join(sorted(f"{u.get('real_name') or u['name']} (@{u['name']})" for u in exact)[:8])
        raise Refused(f"More than one person fits {name}: {options}. Ask which." if exact else f"I can't find {name} on Slack.")
    return exact[0]["id"], exact[0].get("real_name") or exact[0]["name"]


def safe(text):
    """Exactly the approved words: nothing in them can tag a channel or a person."""
    return text.replace("&", "&amp;").replace("<", "&lt;").replace(">", "&gt;")


def send(where, thread, text):
    """Post as the owner. Returns the link, or None when Slack didn't confirm. Refused means it certainly didn't go."""
    try:
        if where.startswith(("U", "W")):
            where = slack.call("conversations.open", as_user=True, users=where)["channel"]["id"]
        sent = slack.call("chat.postMessage", as_user=True, channel=where, text=safe(text), thread_ts=thread or None, unfurl_links=False)
    except Refused as why:
        if getattr(why, "status", 0) >= 500 or "can't be reached" in str(why):
            return None
        raise
    try:
        return slack.call("chat.getPermalink", as_user=True, channel=sent["channel"], message_ts=sent["ts"])["permalink"]
    except Refused:
        return "no link"
