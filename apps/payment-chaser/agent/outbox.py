"""Messages to other chats: customers and the owner. The kit's clock delivers them within a minute.

Words for a customer start as a draft. The owner sees it, then approves it by its number, and
exactly those words go out. A message that is withdrawn is never sent, even when the clock has
already picked it up. The same file is in each app that serves customers.
"""
import json
import re
import subprocess
import time
from datetime import datetime
from pathlib import Path

from kit import clock, people, store
from kit.mcp import TOOLS, Refused, tool

SHOWN = 5       # seconds a draft must exist before a yes counts, so it isn't approved in the same breath
BIGGEST = 5_000_000
on_approve = {}  # kind of draft -> function(db, number, draft) that checks it once more; it may raise Refused
report = {"ask": ""}  # what the owner's daily report should do

for name in ("remind", "schedule_work", "scheduled", "unschedule"):  # strangers write here, so nobody gets a general scheduler
    TOOLS.pop(name, None)

store.tables("""
CREATE TABLE IF NOT EXISTS outbox(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ref TEXT NOT NULL, about TEXT NOT NULL, text TEXT NOT NULL, due REAL NOT NULL,
  nudge INTEGER NOT NULL DEFAULT 0, withdrawn INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS drafts(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ref TEXT NOT NULL, about TEXT NOT NULL, messages TEXT NOT NULL, extra TEXT NOT NULL,
  nudge INTEGER NOT NULL, made REAL NOT NULL, state TEXT NOT NULL DEFAULT 'waiting');
CREATE TABLE IF NOT EXISTS seen(ref TEXT PRIMARY KEY, at REAL NOT NULL);
-- Runs just before a message is sent. Skips a nudge while an earlier one still waits for the person to write.
CREATE TRIGGER IF NOT EXISTS one_nudge BEFORE INSERT ON kit_runs
WHEN EXISTS(
  SELECT 1 FROM outbox me JOIN outbox old ON old.ref=me.ref AND old.id<>me.id AND old.nudge JOIN kit_runs r ON r.job=old.id
  WHERE me.id=NEW.job AND me.nudge AND r.state='held' AND r.updated>COALESCE((SELECT at FROM seen WHERE ref=me.ref),0))
BEGIN
  UPDATE kit_runs SET text='NOTHING TO SEND' WHERE job=NEW.job AND due=NEW.due;
  INSERT OR IGNORE INTO kit_runs(job,due,state,text,updated) VALUES(NEW.job,NEW.due,'quiet','NOTHING TO SEND',NEW.updated);
END;
""")


def customer():
    """This chat's reference, noting that the person has just written."""
    ref = people.here()
    with store.change() as db:
        db.execute("INSERT INTO seen VALUES(?,?) ON CONFLICT(ref) DO UPDATE SET at=excluded.at", (ref, time.time()))
    return ref


def one_line(text, most=300):
    """Someone else's words, made safe to quote inside a message or list."""
    text = " ".join(re.sub(r"[\x00-\x1f\x7f\u2028\u2029]", " ", text).split())
    return text if len(text) <= most else text[:most - 3] + "..."


def day(moment):
    return f"{datetime.fromtimestamp(moment, clock.zone(clock.local_zone())):%a %d %b %Y, %H:%M}"


def moment(when):
    """A local date and time such as 2027-01-05T10:00, in seconds."""
    try:
        found = datetime.fromisoformat(when)
    except ValueError:
        raise Refused("Use a date and time such as 2027-01-05T10:00.") from None
    return (found if found.tzinfo else found.replace(tzinfo=clock.zone(clock.local_zone()))).timestamp()


def queue(db, ref, about, text, due=None, nudge=False, kind="text", at=None, days=None):
    now = time.time()
    due = due or now
    number = db.execute("INSERT INTO outbox(ref,about,text,due,nudge) VALUES(?,?,?,?,?)", (ref, about, text, due, nudge)).lastrowid
    db.execute("INSERT INTO kit_jobs(id,ref,kind,body,next,at,days,zone,created) VALUES(?,?,?,?,?,?,?,?,?)",
               (number, ref, kind, text, due, at, days, clock.local_zone(), now))


def tell_owner(db, text):
    for row in db.execute("SELECT ref FROM kit_owner").fetchall():
        queue(db, row["ref"], "owner", text)


def withdraw(db, about, before=float("inf")):
    """Take back every draft and waiting message about something, or only messages due before a moment. Returns how many messages."""
    db.execute("UPDATE drafts SET state='withdrawn' WHERE about=? AND state='waiting'", (about,))
    db.execute("UPDATE outbox SET withdrawn=1 WHERE about=? AND due<? AND id IN (SELECT id FROM kit_jobs)", (about, before))
    return db.execute("DELETE FROM kit_jobs WHERE id IN (SELECT id FROM outbox WHERE about=? AND due<?)", (about, before)).rowcount


def propose(db, ref, about, messages, extra=None, nudge=False):
    """Save a draft of [(when or None, words)] and return what to show the owner. It replaces an earlier draft about the same thing."""
    for _, text in messages:
        if not text.strip() or len(text) > 1500:
            raise Refused("A message needs words, at most 1500 characters.")
    db.execute("UPDATE drafts SET state='replaced' WHERE about=? AND state='waiting'", (about,))
    number = db.execute("INSERT INTO drafts(ref,about,messages,extra,nudge,made) VALUES(?,?,?,?,?,?)",
                        (ref, about, json.dumps([(w, t.strip()) for w, t in messages]), json.dumps(extra or {}), nudge, time.time())).lastrowid
    words = "\n".join(f"{day(w) if w else 'As soon as you approve'}:\n\"{t.strip()}\"" for w, t in messages)
    return f"Draft {number}, not sent. Show the owner these exact words and ask for a yes:\n{words}"


@tool
def approve(draft: int) -> str:
    """Owner only: send a draft exactly as shown. Only after the owner has read its words and said yes to it in a later message."""
    people.need_owner()
    now = time.time()
    with store.change() as db:
        row = db.execute("SELECT * FROM drafts WHERE id=?", (draft,)).fetchone()
        if not row or row["state"] != "waiting":
            raise Refused(f"Draft {draft} isn't waiting for approval{' (' + row['state'] + ')' if row else ''}.")
        if now - row["made"] < SHOWN:
            raise Refused("That was very quick. If the owner has already read these exact words and said yes, call approve again now. Otherwise show them and wait.")
        messages = json.loads(row["messages"])
        if any(when and when < now for when, _ in messages):
            raise Refused("A time in that draft has passed. Make a new draft.")
        kind, _, number = row["about"].partition(" ")
        on_approve[kind](db, int(number), row)
        for when, text in messages:
            queue(db, row["ref"], row["about"], text, when, row["nudge"])
        db.execute("UPDATE drafts SET state='approved' WHERE id=?", (draft,))
    return "Approved, not sent yet. It goes out at the time shown, or within a minute. undelivered tells whether it arrived."


@tool
def discard(draft: int) -> str:
    """Owner only: drop a draft without sending it."""
    people.need_owner()
    with store.change() as db:
        if not db.execute("UPDATE drafts SET state='discarded' WHERE id=? AND state='waiting'", (draft,)).rowcount:
            raise Refused(f"Draft {draft} isn't waiting.")
    return "Dropped."


@tool
def undelivered() -> str:
    """Owner only: messages that didn't arrive, are still waiting or are about to go out, and why."""
    people.need_owner()
    found = store.rows("""SELECT o.*, r.state, r.note FROM outbox o JOIN kit_runs r ON r.job=o.id
        WHERE o.withdrawn=0 AND o.about<>'report' AND r.state IN ('held','failed','missed','retry','quiet') ORDER BY o.id DESC LIMIT 20""")
    why = {"held": "waits until they write", "quiet": "skipped, an earlier one still waits until they write"}
    leaving = store.rows("""SELECT o.* FROM outbox o JOIN kit_jobs j ON j.id=o.id LEFT JOIN kit_runs r ON r.job=o.id
        WHERE o.about<>'report' AND j.next<=? AND r.job IS NULL ORDER BY o.id LIMIT 20""", time.time())
    lines = [f"- {o['about']}: approved, not sent yet, goes out within a minute. \"{one_line(o['text'], 80)}\"" for o in leaving]
    return "\n".join(lines + [f"- {day(o['due'])}, {o['about']}: {why.get(o['state']) or o['note'] or o['state']}. \"{one_line(o['text'], 80)}\"" for o in found]) or "Everything sent so far arrived."


@tool
def daily_report(at: str = "", days: str = "daily") -> str:
    """Owner only: send this chat a summary at a set time, such as at=18:00 and days=mon-fri. Leave `at` empty to stop it."""
    people.need_owner()
    ref = people.here()
    if at and not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", at):
        raise Refused("Use a 24-hour time such as 18:00.")
    due = clock.following(at, days, clock.local_zone(), time.time()) if at else None
    with store.change() as db:
        db.execute("DELETE FROM kit_jobs WHERE ref=? AND id IN (SELECT id FROM outbox WHERE about='report')", (ref,))
        if at:
            queue(db, ref, "report", report["ask"], due, kind="ask", at=at, days=days)
    return f"The first one comes {day(due)}." if at else "No more daily summaries."


def owner_text(path):
    """The text of a file the owner attached. Only the attachments folder is open, and only to the owner."""
    people.need_owner()
    folder = (store.HOME / ".relay/attachments").resolve()
    file = (store.HOME / Path(path)).resolve()
    if folder not in file.parents or not file.is_file():
        raise Refused("I can only open a file attached to this chat.")
    return file_text(file)


def file_text(file):
    if file.stat().st_size > BIGGEST:
        raise Refused(f"{file.name} is too big.")
    if file.suffix.lower() in (".doc", ".docx", ".rtf", ".odt", ".html", ".htm"):
        done = subprocess.run(["/usr/bin/textutil", "-noload", "-convert", "txt", "-stdout", str(file)], capture_output=True, timeout=60)
        data = done.stdout
    elif file.suffix.lower() in (".txt", ".md", ".csv"):
        data = file.read_bytes()
    else:
        raise Refused(f"I can't read {file.name}. Use Word, text, Markdown, HTML or CSV, or paste the words.")
    for coding in ("utf-8-sig", "cp1252"):
        try:
            text = data.decode(coding)
            break
        except UnicodeDecodeError:
            text = ""
    if not text.strip() or "\0" in text:
        raise Refused(f"I couldn't read any words in {file.name}.")
    return text
