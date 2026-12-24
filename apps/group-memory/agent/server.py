"""Group Memory's tools. What is saved belongs to the chat it was saved in: every query
here is tied to people.here(), and no tool takes a chat as an argument.

The agent reads the group's messages itself, by number (m1, m2 and so on), in the record
CatalEx keeps. These tools only see what the agent saves, so `read_to` keeps the place."""
import contextlib
import re
import time
from datetime import datetime

from kit import clock, mcp, people, store
from kit.mcp import Refused, tool

store.tables("""
CREATE TABLE IF NOT EXISTS chats(ref TEXT PRIMARY KEY, last INTEGER NOT NULL DEFAULT 0, read_to INTEGER NOT NULL DEFAULT 0, read_at REAL);
CREATE TABLE IF NOT EXISTS items(
  ref TEXT NOT NULL, n INTEGER NOT NULL, kind TEXT NOT NULL, text TEXT NOT NULL, who TEXT NOT NULL, day TEXT NOT NULL, time TEXT NOT NULL,
  list TEXT NOT NULL, message INTEGER NOT NULL, done INTEGER NOT NULL DEFAULT 0, job INTEGER, job_made REAL, created REAL NOT NULL, PRIMARY KEY(ref, n));
CREATE TABLE IF NOT EXISTS forgotten(ref TEXT NOT NULL, message INTEGER NOT NULL, PRIMARY KEY(ref, message));
""")
KINDS = {"plan": "Plans", "decision": "Decisions", "task": "Who is doing what", "date": "Dates", "list": "Lists", "note": "Notes"}
FIELDS = {"kind": str, "text": str, "who": str, "day": str, "time": str, "list": str, "message": int}
MOST = 2000


def check(field, value):
    """One field as it is stored, or a refusal."""
    if type(value) is not FIELDS[field]:
        raise Refused(f"{field} should be {'a number' if FIELDS[field] is int else 'text'}.")
    if field == "message":
        if value < 0:
            raise Refused("message is a number such as 45 for m45.")
        return value
    value = " ".join(value.split())
    if field == "kind" and value not in KINDS:
        raise Refused("kind is one of " + ", ".join(KINDS) + ".")
    if field == "text" and not 0 < len(value) <= 500 or len(value) > 500:
        raise Refused(f"{field} can have up to 500 characters, and text can't be empty.")
    if value and field in ("day", "time"):
        shape, sample = ("%Y-%m-%d", "2027-01-05") if field == "day" else ("%H:%M", "19:30")
        try:
            if datetime.strptime(value, shape).strftime(shape) != value:
                raise ValueError
        except ValueError:
            raise Refused(f"{field} should look like {sample}.") from None
    return value


def reminder(item):
    """The item's reminder that is still to come. A sent one's number can be used again, so its birth time must match too."""
    return store.one("SELECT * FROM kit_jobs WHERE id=? AND ref=? AND created=?", item["job"], item["ref"], item["job_made"]) if item["job"] else None


def line(item):
    when = " ".join(x for x in (item["day"], item["time"]) if x)
    said = ", ".join(x for x in (item["who"], f"m{item['message']}" if item["message"] else "") if x)
    job = reminder(item)
    note = f" [reminder {datetime.fromtimestamp(job['next'], clock.zone(job['zone'])):%a %Y-%m-%d %H:%M} {job['zone']}]" if job else ""
    return f"#{item['n']} {'(done) ' if item['done'] else ''}{item['text']}{' | ' + when if when else ''}{' | ' + said if said else ''}{note}"


def find(number):
    item = store.one("SELECT * FROM items WHERE ref=? AND n=?", people.here(), number)
    if not item:
        raise Refused(f"There is no #{number} in this chat.")
    return item


def drop_job(db, ref, job):
    """Cancel a reminder, and don't keep the words it would have sent."""
    if db.execute("DELETE FROM kit_jobs WHERE id=? AND ref=?", (job, ref)).rowcount:
        db.execute("DELETE FROM kit_runs WHERE job=?", (job,))


def words(item):
    day = f"{datetime.fromisoformat(item['day']):%a %d %b}" if item["day"] else ""
    when = " ".join(x for x in (day, item["time"]) if x)
    return f"Reminder: {item['text']}{' (' + item['who'] + ')' if item['who'] else ''}{', ' + when if when else ''}"


@tool
def memory(kind: str = "", search: str = "", after_message: int = 0, with_done: bool = False) -> str:
    """What this group has saved, and how far its messages have been read. Call it first in every answer about the group. Narrow by kind (plan, decision, task, date, list, note), by words in search, or to things said after message number after_message."""
    ref = people.here()
    chat = store.one("SELECT * FROM chats WHERE ref=?", ref)
    items = store.rows("SELECT * FROM items WHERE ref=? AND message>=? ORDER BY day='', day, time, n", ref, after_message + 1 if after_message else 0)
    wanted = [w.lower() for w in search.split()]
    items = [i for i in items if (not kind or i["kind"] == check("kind", kind)) and (with_done or not i["done"])
             and all(w in f"{i['text']} {i['who']} {i['list']} {i['day']}".lower() for w in wanted)]
    out = [f"Messages read up to m{chat['read_to']}, on {datetime.fromtimestamp(chat['read_at'], clock.zone(clock.local_zone())):%a %Y-%m-%d %H:%M}."
           if chat and chat["read_to"] else "No messages read yet."]
    for name, title in KINDS.items():
        for part in sorted({i["list"].lower() for i in items if i["kind"] == name}):
            here = [i for i in items if i["kind"] == name and i["list"].lower() == part]
            out += [f"{title}{': ' + here[0]['list'] if part else ''}"] + [line(i) for i in here]
    return "\n".join(out if len(out) > 1 else out + ["Nothing saved matches." if kind or search or after_message else "Nothing is saved yet."])


@tool
def save(items: list[dict] = [], read_to: int = 0) -> str:
    """Save things this group agreed or asked to keep. Each item: kind (plan, decision, task, date, list, note) and text, and where known who, day (2027-01-05), time (19:30), list (the list's name) and message (45 for m45). One item for each thing on a list. read_to is the number of the last message you have read; give it once everything up to there is saved, even with no items."""
    ref, out = people.here(), []
    ready = []
    for item in items:
        extra, missing = set(item) - set(FIELDS), {"kind", "text"} - set(item)
        if extra or missing:
            raise Refused(f"Each item needs kind and text, and may have {', '.join(f for f in FIELDS if f not in ('kind', 'text'))}.")
        ready.append({f: check(f, item.get(f, FIELDS[f]())) for f in FIELDS})
    with store.change() as db:
        db.execute("INSERT OR IGNORE INTO chats(ref) VALUES(?)", (ref,))
        last = db.execute("SELECT last FROM chats WHERE ref=?", (ref,)).fetchone()[0]
        if db.execute("SELECT count(*) FROM items WHERE ref=?", (ref,)).fetchone()[0] + len(ready) > MOST:
            raise Refused(f"This group already keeps {MOST} things. Forget some first.")
        for item in ready:
            if item["message"] and db.execute("SELECT 1 FROM forgotten WHERE ref=? AND message=?", (ref, item["message"])).fetchone():
                out.append(f"Left out something from m{item['message']}: the group asked me to forget it.")
                continue
            same = [r for r in db.execute("SELECT * FROM items WHERE ref=? AND kind=? AND day=? AND time=? AND done=0", (ref, item["kind"], item["day"], item["time"]))
                    if (r["text"].lower(), r["list"].lower(), r["who"].lower()) == (item["text"].lower(), item["list"].lower(), item["who"].lower())]
            if same:
                out.append(f"Already saved: {line(same[0])}")
                continue
            last += 1
            db.execute("INSERT INTO items(ref,n,created,kind,text,who,day,time,list,message) VALUES(?,?,?,?,?,?,?,?,?,?)", (ref, last, time.time(), *item.values()))
            out.append("Saved " + line(db.execute("SELECT * FROM items WHERE ref=? AND n=?", (ref, last)).fetchone()))
        db.execute("UPDATE chats SET last=? WHERE ref=?", (last, ref))
        if read_to > 0:
            db.execute("UPDATE chats SET read_to=?, read_at=? WHERE ref=?", (read_to, time.time(), ref))
            out.append(f"Read up to m{read_to}.")
    return "\n".join(out or ["Nothing to save."])


@tool
def change(number: int, text: str = "", who: str = "", day: str = "", time: str = "", list: str = "") -> str:
    """Change a saved thing by its number, when the group changes its mind. Give only what changes. Its reminder moves by the same amount."""
    item = find(number)
    new = {f: check(f, v) for f, v in (("text", text), ("who", who), ("day", day), ("time", time), ("list", list)) if v}
    if not new:
        raise Refused("Say what should change.")
    job = reminder(item)
    after, note = {**dict(item), **new}, ""
    with store.change() as db:
        db.execute("UPDATE items SET " + ",".join(f"{f}=?" for f in new) + " WHERE ref=? AND n=?", (*new.values(), item["ref"], number))
        if job:
            due = job["next"]
            if item["day"] and (item["day"], item["time"]) != (after["day"], after["time"]):
                old, moved = (datetime.fromisoformat(f"{i['day']}T{i['time'] or '09:00'}") for i in (item, after))
                tz = clock.zone(job["zone"])
                due = (datetime.fromtimestamp(due, tz) + (moved - old)).timestamp()  # the same wall-clock distance
            if due <= datetime.now().timestamp():
                drop_job(db, item["ref"], job["id"])
                db.execute("UPDATE items SET job=NULL WHERE ref=? AND n=?", (item["ref"], number))
                note = "\nIts reminder would now be in the past, so I removed it."
            else:
                db.execute("UPDATE kit_jobs SET next=?, body=? WHERE id=?", (due, words(after), job["id"]))
    return line(find(number)) + note


@tool
def done(number: int, undo: bool = False) -> str:
    """Tick off a task or something on a list, or put it back with undo. Its reminder is cancelled."""
    item = find(number)
    job = reminder(item)
    with store.change() as db:
        db.execute("UPDATE items SET done=?, job=NULL WHERE ref=? AND n=?", (int(not undo), item["ref"], number))
        if job:
            drop_job(db, item["ref"], job["id"])
    return line(find(number))


@tool
def remind_about(number: int, when: str, timezone: str = "") -> str:
    """Remind the whole group about a saved thing once, at when=2027-01-05T09:30. Check time_now first. A new reminder replaces the old one. For anything not saved, or repeating, use remind."""
    item = find(number)
    old, job = reminder(item), int(re.match(r"#(\d+)", clock.add("text", words(item), when, zone_name=timezone))[1])
    with store.change() as db:
        db.execute("UPDATE items SET job=?, job_made=(SELECT created FROM kit_jobs WHERE id=?) WHERE ref=? AND n=?", (job, job, item["ref"], number))
        if old:
            drop_job(db, item["ref"], old["id"])
    return "The group will be reminded. " + line(find(number))


def wiped(ref, act):
    """Run a removal so the words are gone from the file too, not only from view."""
    with store.change() as db:
        db.execute("PRAGMA secure_delete=ON")
        result = act(db)
        # Copies of scheduled answers may repeat what was forgotten. Keep those still to be sent.
        db.execute("DELETE FROM kit_runs WHERE state NOT IN ('started','retry') AND (job IN (SELECT id FROM kit_jobs WHERE ref=?) OR job NOT IN (SELECT id FROM kit_jobs))", (ref,))
    with contextlib.closing(store.connect()) as db:
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    return result


@tool
def forget(numbers: list[int] = [], reminders: list[int] = []) -> str:
    """Erase saved things by their numbers, and reminders by theirs (see scheduled). Anyone in the group may ask, with no reason needed. Look with memory (with_done=true) and scheduled first, so nothing about it is missed."""
    ref, items = people.here(), [find(n) for n in dict.fromkeys(numbers)]
    for job in reminders:
        if not store.one("SELECT 1 FROM kit_jobs WHERE id=? AND ref=?", job, ref):
            raise Refused(f"There is no reminder #{job} in this chat.")
    if not items and not reminders:
        raise Refused("Say which numbers to forget.")

    linked = [job["id"] for job in map(reminder, items) if job]

    def act(db):
        for item in items:
            db.execute("DELETE FROM items WHERE ref=? AND n=?", (ref, item["n"]))
            if item["message"]:  # so reading the old messages again doesn't bring it back
                db.execute("INSERT OR IGNORE INTO forgotten VALUES(?,?)", (ref, item["message"]))
        for job in {*reminders, *linked}:
            drop_job(db, ref, job)
    wiped(ref, act)
    return f"Forgotten: {len(items)} saved, {len(reminders)} reminders. The messages themselves are still in the group's chat."


@tool
def forget_everything(count: int = -1) -> str:
    """Erase all this group has saved and every reminder. Without count it only says how many things there are. Tell the group that number, and call again with it only after someone answers yes."""
    ref = people.here()
    here = store.one("SELECT (SELECT count(*) FROM items WHERE ref=?) + (SELECT count(*) FROM kit_jobs WHERE ref=?) AS n", ref, ref)["n"]
    if count != here:
        raise Refused(f"This would erase {here} things, reminders included, for the whole group. Ask first, then call again with count={here}.")

    def act(db):
        db.execute("INSERT OR IGNORE INTO forgotten SELECT ref,message FROM items WHERE ref=? AND message>0", (ref,))
        db.execute("DELETE FROM kit_runs WHERE job IN (SELECT id FROM kit_jobs WHERE ref=?)", (ref,))
        db.execute("DELETE FROM kit_jobs WHERE ref=?", (ref,))
        db.execute("DELETE FROM items WHERE ref=?", (ref,))
    wiped(ref, act)
    return f"Erased {here} things."


if __name__ == "__main__":
    mcp.serve("group-memory")
