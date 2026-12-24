"""Requests and decisions by Slack direct message, through the owner's own Slack app.

Slack says which account wrote each message, so that is who the person is. Exact answers
(approve 12, decline 12 too late, send 12, drop 12, status) are carried out here by code.
Everything else goes to the agent, which can only turn it into a request of the person who
wrote it, and that person has to answer "send 12" before it goes anywhere.
"""
import html
import re
import time

from kit import slack, store
from kit.mcp import Refused

import book

store.tables("""
CREATE TABLE IF NOT EXISTS slack_rooms(person INTEGER PRIMARY KEY, channel TEXT NOT NULL, read_to TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS slack_in(
  id INTEGER PRIMARY KEY AUTOINCREMENT, channel TEXT NOT NULL, ts TEXT NOT NULL, person INTEGER NOT NULL, about INTEGER, text TEXT NOT NULL, state TEXT NOT NULL DEFAULT 'new', UNIQUE(channel, ts));
""")
DECISION = re.compile(r"(approved?|declined?|send|drop)\b\s*#?(\d+)?\s*[.!,:;-]*\s*(.*)", re.I | re.S)


def send_waiting():
    """Post what is queued for Slack. Marked before it is posted, so a crash never sends it twice."""
    for row in store.rows("SELECT * FROM outbox WHERE way='slack' AND state='planned' ORDER BY id"):
        with store.change() as db:
            if not db.execute("UPDATE outbox SET state='sending' WHERE id=? AND state='planned'", (row["id"],)).rowcount:
                continue
        state, channel, ts = "sent", None, None
        try:
            channel, ts = slack.post(row["address"], html.escape(row["text"], quote=False))
        except Refused as problem:  # no answer at all: Slack may have it, so it stays "sending" and the owner sees it
            state = "sending" if getattr(problem, "status", 1) == 0 else "failed"
        with store.change() as db:
            db.execute("UPDATE outbox SET state=?, channel=?, ts=?, read_to=? WHERE id=?", (state, channel, ts, ts, row["id"]))


def link(db, person, account):
    db.execute("UPDATE people SET slack=? WHERE id=?", (account, person))
    db.execute("DELETE FROM slack_rooms WHERE person=?", (person,))


def fetch(who):
    """Save one person's new messages: in the direct chat, and in threads under what we sent them."""
    room = store.one("SELECT * FROM slack_rooms WHERE person=?", who["id"])
    if not room:  # start from now: older messages weren't meant for this
        channel = slack.call("conversations.open", users=who["slack"])["channel"]["id"]
        with store.change() as db:
            db.execute("INSERT OR IGNORE INTO slack_rooms VALUES(?,?,?)", (who["id"], channel, f"{time.time():.6f}"))
        return
    found = [(room["channel"], m, None) for m in slack.history(room["channel"], room["read_to"])]
    threads = store.rows("""SELECT o.* FROM outbox o JOIN requests r ON r.id=o.request WHERE o.person=? AND o.address=? AND o.way='slack' AND o.state='sent' AND o.ts IS NOT NULL
        AND r.state IN ('draft','waiting') ORDER BY o.id DESC LIMIT 20""", who["id"], who["slack"])
    for sent in threads:
        found += [(sent["channel"], m, sent) for m in slack.replies(sent["channel"], sent["ts"], sent["read_to"])]
    with store.change() as db:
        for channel, m, sent in found:
            if m.get("user") == who["slack"] and not m.get("subtype") and not m.get("bot_id") and m.get("text", "").strip():
                db.execute("INSERT OR IGNORE INTO slack_in(channel,ts,person,about,text) VALUES(?,?,?,?,?)", (channel, m["ts"], who["id"], sent["request"] if sent else None, html.unescape(m["text"])[:2000]))
            if sent:
                db.execute("UPDATE outbox SET read_to=? WHERE id=? AND CAST(read_to AS REAL)<?", (m["ts"], sent["id"], float(m["ts"])))
            else:
                db.execute("UPDATE slack_rooms SET read_to=? WHERE person=? AND CAST(read_to AS REAL)<?", (m["ts"], who["id"], float(m["ts"])))


def answer(message, text, request=None):
    """Reply to a message and close it."""
    who = book.by_id(message["person"])
    with store.change() as db:
        if db.execute("UPDATE slack_in SET state='done' WHERE id=? AND state='new'", (message["id"],)).rowcount and text:
            book.queue(db, who["id"], request, "slack", who["slack"], text)


def exact(message):
    """Carry out an exact answer. False when it isn't one."""
    who, text = book.by_id(message["person"]), message["text"].strip()
    if text.lower().strip(" .!?") == "status":
        answer(message, book.status(who))
        return True
    match = DECISION.fullmatch(text)
    if not match:
        return False
    word, number, rest = match[1].lower().replace("ed", "e"), int(match[2] or message["about"] or 0), match[3].strip()
    if not number or (rest and word != "decline"):  # "approve, but only two days" is not a yes
        return False
    try:
        if word in ("approve", "decline"):
            result = book.decide(who, f"Slack {who['slack']}", number, word == "approve", rest)
        else:
            result = (book.send if word == "send" else book.cancel)(who, f"Slack {who['slack']}", number)
    except Refused as problem:
        result = str(problem)
    answer(message, book.WORDING["on Slack, after an answer"].format(result=result))
    return True


def remind():
    now = time.time()
    if time.localtime(now).tm_wday > 4:
        return
    for who in store.rows("SELECT * FROM people WHERE active=1 AND slack IS NOT NULL AND reminded<?", now - book.WAIT):
        held = book.waiting_for(who["id"])
        if held and held[0]["sent"] < now - book.WAIT:
            with store.change() as db:
                if db.execute("UPDATE people SET reminded=? WHERE id=? AND reminded=?", (now, who["id"], who["reminded"])).rowcount:
                    book.queue(db, who["id"], None, "slack", who["slack"], book.reminder(held))


def check():
    """Fetch, act on exact answers, remind, send. Returns (messages for the agent, problems)."""
    book.need_wording()
    bad = []
    for who in store.rows("SELECT * FROM people WHERE active=1 AND slack IS NOT NULL"):
        try:
            fetch(who)
        except Refused as problem:
            bad.append(f"{who['name']}: {problem}")
    left = [m for m in store.rows("SELECT * FROM slack_in WHERE state='new' ORDER BY CAST(ts AS REAL)") if not exact(m)]
    remind()
    send_waiting()
    return left, bad


def one_message(number):
    row = store.one("SELECT * FROM slack_in WHERE id=? AND state='new'", number)
    if not row:
        raise Refused(f"There is no open Slack message {number}.")
    return row


def request(number, kind, values, more, unsent):
    """Turn a message into a request of whoever wrote it, and ask them what is missing or to confirm."""
    message = one_message(number)
    who = book.by_id(message["person"])
    try:
        r = book.draft(who, f"Slack {who['slack']}", kind, values, more, unsent)
        gaps, against = book.missing(r), []
        if gaps:
            text = book.WORDING["on Slack, when something is missing"].format(missing=", ".join(gaps))
        else:
            against = book.problems(r)
            if against and book.kind(r["kind"])["firm"]:
                text = book.WORDING["on Slack, when the rules don't allow it"].format(notes="; ".join(against), n=r["id"])
            else:
                text = book.WORDING["on Slack, to check a request"].format(summary=f'{book.summary(r)}: "{r["what"]}"', approver=book.route(r)["name"], notes="".join(f"\nNote: {p}." for p in against), n=r["id"])
        answer(message, text, r["id"])
    except Refused as problem:
        text = str(problem)
        answer(message, book.WORDING["on Slack, after an answer"].format(result=text))
    send_waiting()
    return text


def other(number):
    kinds = ", ".join(r["name"].lower() for r in store.rows("SELECT name FROM kinds ORDER BY name"))
    answer(one_message(number), book.WORDING["on Slack, when I don't understand"].format(kinds=kinds))
    send_waiting()
