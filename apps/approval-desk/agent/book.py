"""Approval Desk's records and rules: people, requests, decisions, messages and the log.

Who somebody is never comes from what they type. A person is a chat they linked with a one-time
code, or a Slack account the owner picked. An approver's chat also needs the owner's yes, because
CatalEx tells us which chat it is but not whether one person or a group sits behind it.
"""
import hashlib
import json
import re
import time
from datetime import date, datetime, timedelta

from kit import clock, people, store
from kit.mcp import Refused

PER_HOUR, PER_DAY = 18, 95  # CatalEx lets an agent start 20 messages an hour and 100 a day
REMIND_AT, REMIND_DAYS, WAIT = "10:00", "mon-fri", 20 * 3600
OPEN = ("waiting", "approved")

store.tables("""
CREATE TABLE IF NOT EXISTS people(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL COLLATE NOCASE, team TEXT NOT NULL DEFAULT '' COLLATE NOCASE, approver INTEGER REFERENCES people(id),
  slack TEXT UNIQUE, active INTEGER NOT NULL DEFAULT 1, reminded REAL NOT NULL DEFAULT 0);
CREATE UNIQUE INDEX IF NOT EXISTS people_names ON people(name) WHERE active=1;
CREATE TABLE IF NOT EXISTS chats(ref TEXT PRIMARY KEY, person INTEGER NOT NULL REFERENCES people(id), sure INTEGER NOT NULL, since REAL NOT NULL);
CREATE TABLE IF NOT EXISTS codes(code TEXT PRIMARY KEY, person INTEGER NOT NULL REFERENCES people(id), expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS tries(at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS kinds(
  name TEXT PRIMARY KEY COLLATE NOCASE, shape TEXT NOT NULL CHECK(shape IN ('dates','amount','plain')), approver INTEGER REFERENCES people(id), also_ask TEXT NOT NULL DEFAULT '[]',
  firm INTEGER NOT NULL DEFAULT 1, most INTEGER, over INTEGER, over_approver INTEGER REFERENCES people(id), receipt_over INTEGER, most_days INTEGER, notice_days INTEGER, days_a_year INTEGER);
CREATE TABLE IF NOT EXISTS requests(
  id INTEGER PRIMARY KEY AUTOINCREMENT, kind TEXT NOT NULL, person INTEGER NOT NULL REFERENCES people(id), state TEXT NOT NULL DEFAULT 'draft' CHECK(state IN ('draft','waiting','approved','declined','cancelled')),
  what TEXT NOT NULL DEFAULT '', start TEXT, end TEXT, amount INTEGER, receipt TEXT NOT NULL DEFAULT '', more TEXT NOT NULL DEFAULT '{}', notes TEXT NOT NULL DEFAULT '',
  approver INTEGER REFERENCES people(id), sent REAL, decided REAL, reason TEXT NOT NULL DEFAULT '', CHECK(approver IS NULL OR approver<>person));
CREATE TABLE IF NOT EXISTS outbox(
  id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL NOT NULL, person INTEGER, request INTEGER, way TEXT NOT NULL, address TEXT NOT NULL, text TEXT NOT NULL,
  state TEXT NOT NULL, job INTEGER, channel TEXT, ts TEXT, read_to TEXT);
CREATE TABLE IF NOT EXISTS reminders(person INTEGER PRIMARY KEY, job INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS log(
  id INTEGER PRIMARY KEY, at TEXT NOT NULL, who TEXT NOT NULL, through TEXT NOT NULL, did TEXT NOT NULL, request INTEGER, details TEXT NOT NULL, before TEXT NOT NULL, seal TEXT NOT NULL);
CREATE TRIGGER IF NOT EXISTS log_stays BEFORE UPDATE ON log BEGIN SELECT RAISE(ABORT, 'the log cannot be changed'); END;
CREATE TRIGGER IF NOT EXISTS log_keeps BEFORE DELETE ON log BEGIN SELECT RAISE(ABORT, 'the log cannot be changed'); END;
""")

# Every message this desk starts. The owner approves these words once; {…} is filled in from the records.
WORDING = {
    "to the approver": 'Request {n}: {name} asks for {summary}.\nIn their words: "{what}"{notes}\nTo decide, reply: approve {n}. Or: decline {n} and why.',
    "to an approver who hasn't answered": "Still waiting for you:\n{list}\nReply approve or decline, with the number.",
    "to the person who asked": 'Your request {n} ({summary}) was {decision} by {approver} on {day}.{reason}',
    "when a request is cancelled": "Request {n} from {name} ({summary}) was cancelled. There is nothing to do.",
    "on Slack, when something is missing": "I can pass this on once I know: {missing}. Reply here with that.",
    "on Slack, to check a request": "I read this as {summary}. {approver} would decide.{notes}\nReply: send {n}. Or: drop {n}.",
    "on Slack, when the rules don't allow it": "I can't pass this on: {notes}\nReply with what to change, or: drop {n}.",
    "on Slack, after an answer": "{result}",
    "on Slack, when I don't understand": "I take requests here ({kinds}). Say what you need, with dates or the amount. To see yours, reply: status. To decide on one, reply: approve 12. Or: decline 12 and why.",
}


def wording_mark():
    return hashlib.sha256(json.dumps(WORDING, sort_keys=True).encode()).hexdigest()[:6]


def need_wording():
    if store.setting("wording") != wording_mark():
        raise Refused("The owner hasn't approved the wording of my messages yet, so I can't send anything.")


# --- The log

def seal(row):
    return hashlib.sha256(json.dumps(row, ensure_ascii=False).encode()).hexdigest()


def note(db, who, through, did, request=None, details=""):
    last = db.execute("SELECT id,seal FROM log ORDER BY id DESC LIMIT 1").fetchone()
    row = [(last["id"] if last else 0) + 1, datetime.now(clock.zone(clock.local_zone())).isoformat(timespec="seconds"), who, through, did, request, details, last["seal"] if last else ""]
    db.execute("INSERT INTO log VALUES(?,?,?,?,?,?,?,?,?)", (*row, seal(row)))


def log_problem():
    """The first line that was changed or removed, or None."""
    before, number = "", 0
    for row in store.rows("SELECT * FROM log ORDER BY id"):
        number += 1
        if row["id"] != number or row["before"] != before or seal(list(row)[:-1]) != row["seal"]:
            return number
        before = row["seal"]
    return None


# --- Who is who

def me():
    """The person this chat was linked to."""
    row = store.one("SELECT p.*, c.sure FROM chats c JOIN people p ON p.id=c.person WHERE c.ref=? AND p.active=1", people.here())
    if not row:
        raise Refused("I don't know who this chat belongs to yet. The owner can give you a personal code; send it here from your own chat with me.")
    return row


def person(name):
    row = store.one("SELECT * FROM people WHERE name=? AND active=1", name.strip())
    if not row:
        raise Refused(f"There is nobody called {name} on the list.")
    return row


def by_id(number):
    return store.one("SELECT * FROM people WHERE id=?", number) if number else None


def address(who, private=False):
    """(way, address) to reach someone. private: only where the owner is sure it's that person alone."""
    if who["slack"]:
        return "slack", who["slack"]
    row = store.one("SELECT ref FROM chats WHERE person=? AND sure>=? ORDER BY since DESC", who["id"], int(private))
    return ("chat", row["ref"]) if row else (None, "")


# --- Messages

def say(db, who, key, request=None, **values):
    """Queue one message in the approved wording, in the same step as the change it is about."""
    quoted = {k: re.sub(r"\s+", " ", str(v)) if k in ("what", "summary") else str(v) for k, v in values.items()}
    text = WORDING[key].format(**quoted)[:2900]
    way, where = address(who, private=key.startswith("to an approver") or key in ("to the approver", "when a request is cancelled"))
    queue(db, who["id"], request, way, where, text)


def queue(db, who, request, way, where, text):
    now, job = time.time(), None
    if way == "chat":
        planned = [r["at"] for r in db.execute("SELECT at FROM outbox WHERE way='chat' ORDER BY at DESC LIMIT ?", (PER_DAY,))]
        for count, span in ((PER_HOUR, 3600), (PER_DAY, 86400)):
            if len(planned) >= count:
                now = max(now, planned[count - 1] + span)
        job = db.execute("INSERT INTO kit_jobs(ref,kind,body,next,zone,created) VALUES(?,'text',?,?,?,?)", (where, text, now, clock.local_zone(), time.time())).lastrowid
    db.execute("INSERT INTO outbox(at,person,request,way,address,text,state,job) VALUES(?,?,?,?,?,?,?,?)", (now, who, request, way or "none", where, text, "planned" if way else "nowhere", job))


def undelivered():
    """Messages that didn't reach anyone, for the owner."""
    return store.rows("""SELECT o.at, p.name, o.request, coalesce(r.note, CASE o.state WHEN 'nowhere' THEN 'no chat or Slack account linked' WHEN 'sending' THEN 'Slack may or may not have got it' ELSE 'Slack refused it' END) AS why
        FROM outbox o LEFT JOIN people p ON p.id=o.person LEFT JOIN kit_runs r ON o.way='chat' AND r.job=o.job AND r.due=o.at
        WHERE r.state IN ('failed','missed') OR o.state IN ('nowhere','failed','sending') ORDER BY o.at DESC LIMIT 20""")


def waiting_for(who, run=store.rows):
    return run("SELECT r.*, p.name FROM requests r JOIN people p ON p.id=r.person WHERE r.approver=? AND r.state='waiting' ORDER BY r.sent", who)


def refresh_reminder(db, who):
    """One repeating reminder per approver, listing what waits. It exists only while something does."""
    old = db.execute("SELECT job FROM reminders WHERE person=?", (who,)).fetchone()
    if old:
        db.execute("DELETE FROM kit_jobs WHERE id=?", (old["job"],))
        db.execute("DELETE FROM reminders WHERE person=?", (who,))
    held = waiting_for(who, lambda sql, *v: db.execute(sql, v).fetchall())
    way, where = address(by_id(who), private=True)
    if not held or way != "chat":
        return  # Slack reminders go out with the Slack check
    due = clock.following(REMIND_AT, REMIND_DAYS, clock.local_zone(), max(time.time(), held[0]["sent"] + WAIT))
    job = db.execute("INSERT INTO kit_jobs(ref,kind,body,next,at,days,zone,created) VALUES(?,'text',?,?,?,?,?,?)",
                     (where, reminder(held), due, REMIND_AT, REMIND_DAYS, clock.local_zone(), time.time())).lastrowid
    db.execute("INSERT INTO reminders VALUES(?,?)", (who, job))


def reminder(held):
    return WORDING["to an approver who hasn't answered"].format(list="\n".join(f"{r['id']}. {r['name']}: {summary(r)}" for r in held))[:2900]


# --- Requests

def money(cents):
    return f"{store.setting('currency') or ''} {cents / 100:,.2f}".strip()


def day(text):
    return f"{(d := date.fromisoformat(text)).day} {d:%b %Y}"


def workdays(start, end):
    first, last = date.fromisoformat(start), date.fromisoformat(end)
    return [d for n in range((last - first).days + 1) if (d := first + timedelta(days=n)).weekday() < 5]


def summary(r):
    if r["start"] and r["end"]:
        n = len(workdays(r["start"], r["end"]))
        when = day(r["start"]) if r["start"] == r["end"] else f"{day(r['start'])} to {day(r['end'])}"
        return f"{r['kind']}, {when} ({n} working day{'' if n == 1 else 's'})"
    return f"{r['kind']}, {money(r['amount'])}" if r["amount"] is not None else r["kind"]


def kind(name):
    row = store.one("SELECT * FROM kinds WHERE name=?", name.strip())
    if not row:
        raise Refused(f"There is no kind of request called {name}. There is: {', '.join(r['name'] for r in store.rows('SELECT name FROM kinds ORDER BY name')) or 'nothing yet; the owner sets them up'}.")
    return row


def missing(r):
    k, more = kind(r["kind"]), json.loads(r["more"])
    gaps = [] if r["what"] else ["what it is for"]
    if k["shape"] == "dates":
        gaps = [label for field, label in (("start", "the first day"), ("end", "the last day")) if not r[field]] + gaps
    if k["shape"] == "amount" and r["amount"] is None:
        gaps.insert(0, "the amount")
    return gaps + [q for q in json.loads(k["also_ask"]) if not more.get(q)]


def problems(r):
    """What the owner's rules say about a complete request."""
    k, found, today = kind(r["kind"]), [], datetime.now(clock.zone(clock.local_zone())).date()
    if k["shape"] == "amount":
        if k["most"] is not None and r["amount"] > k["most"]:
            found.append(f"the most for {k['name']} is {money(k['most'])}")
        if k["receipt_over"] is not None and r["amount"] > k["receipt_over"] and not r["receipt"]:
            found.append(f"above {money(k['receipt_over'])} it needs a receipt number or link")
    if k["shape"] == "dates":
        days = workdays(r["start"], r["end"])
        if k["most_days"] is not None and len(days) > k["most_days"]:
            found.append(f"the most is {k['most_days']} working days at a time")
        if k["notice_days"] is not None and (date.fromisoformat(r["start"]) - today).days < k["notice_days"]:
            found.append(f"it needs {k['notice_days']} days' notice")
        if k["days_a_year"] is not None:
            taken = [d for o in store.rows("SELECT * FROM requests WHERE person=? AND kind=? AND state IN ('waiting','approved') AND id<>?", r["person"], r["kind"], r["id"]) for d in workdays(o["start"], o["end"])]
            for year in sorted({d.year for d in days}):
                used, wants = sum(d.year == year for d in taken), sum(d.year == year for d in days)
                if used + wants > k["days_a_year"]:
                    found.append(f"that makes {used + wants} of {k['days_a_year']} days in {year}")
    return found


def clashes(r):
    """Others in the same team who are away, or asked to be, on those days."""
    if not r["start"]:
        return []
    return store.rows("""SELECT p.name, r.start, r.end, r.state FROM requests r JOIN people p ON p.id=r.person JOIN people mine ON mine.id=?
        WHERE p.id<>mine.id AND mine.team<>'' AND p.team=mine.team AND r.state IN ('waiting','approved') AND r.start<=? AND r.end>=? ORDER BY r.start""", r["person"], r["end"], r["start"])


def route(r):
    """Who decides: the approver for large amounts, else the person's own, else the kind's. Never the person who asks."""
    k, who = kind(r["kind"]), by_id(r["person"])
    large = k["over"] is not None and r["amount"] is not None and r["amount"] > k["over"]
    for number in [k["over_approver"]] if large else [who["approver"], k["approver"]]:
        found = by_id(number)
        if found and found["active"] and found["id"] != who["id"]:
            if not address(found, private=True)[0]:
                raise Refused(f"{found['name']} decides on this but isn't connected yet. The owner can fix that.")
            return found
    raise Refused("Nobody can decide on this yet, and nobody approves their own request. The owner needs to name an approver.")


def notes_for_approver(r):
    lines = [f"Check: {p}." for p in problems(r)]
    lines += [f"Receipt: {r['receipt']}"] if r["receipt"] else []
    lines += [f"{q}: {a}" for q, a in json.loads(r["more"]).items()]
    lines += [f"Also away: {c['name']}, {day(c['start'])} to {day(c['end'])}{'' if c['state'] == 'approved' else ' (not decided yet)'}." for c in clashes(r)]
    return "".join("\n" + re.sub(r"\s+", " ", line) for line in lines)


FIELDS = ("what", "start", "end", "amount", "receipt")


def clean(k, values):
    """Checked values for the fields someone gave."""
    out = {f: v for f, v in values.items() if f in FIELDS and v not in ("", None)}
    for field in ("what", "receipt"):
        if len(out.get(field, "")) > 500:
            raise Refused("Keep it under 500 characters.")
    for field in ("start", "end"):
        if field in out:
            try:
                out[field] = str(date.fromisoformat(out[field]))
            except ValueError:
                raise Refused("Use dates such as 2027-01-31.") from None
            if k["shape"] != "dates":
                raise Refused(f"{k['name']} has no dates.")
            if abs((date.fromisoformat(out[field]) - date.today()).days) > 800:
                raise Refused("That date is too far away. Check the year.")
    if "amount" in out:
        out["amount"] = cents(out["amount"])
        if k["shape"] != "amount":
            raise Refused(f"{k['name']} has no amount.")
    return out


def cents(text):
    text = str(text).replace(",", "").strip()
    if not re.fullmatch(r"\d{1,9}(\.\d{1,2})?", text) or float(text) == 0:
        raise Refused("Give the amount as a number such as 249.50.")
    whole, _, part = text.partition(".")
    return int(whole) * 100 + int(part.ljust(2, "0") if part else 0)


def draft(who, through, kind_name, values, more, number=0):
    """Start a request or add to one that hasn't been sent. Returns its row."""
    if number:
        r = store.one("SELECT * FROM requests WHERE id=? AND person=? AND state='draft'", number, who["id"])
        if not r:
            raise Refused(f"There is no unsent request {number} of yours.")
        k = kind(kind_name or r["kind"])
        if k["name"] != r["kind"]:
            raise Refused(f"Request {number} is for {r['kind']}. Start a new one for {k['name']}.")
    else:
        r, k = None, kind(kind_name)
    fields = clean(k, values)
    asked = {q.lower(): q for q in json.loads(k["also_ask"])}
    extra = {asked[q.lower()]: str(a)[:300] for q, a in more.items() if q.lower() in asked and str(a).strip()}
    start, end = (fields.get(f) or (r[f] if r else None) for f in ("start", "end"))
    if start and end and (end < start or (date.fromisoformat(end) - date.fromisoformat(start)).days > 366):
        raise Refused("The last day has to be on or after the first, within a year.")
    if start and end and not workdays(start, end):
        raise Refused("Those days are a weekend, so there is nothing to approve.")
    with store.change() as db:
        if not r:
            if db.execute("SELECT count(*) FROM requests WHERE person=? AND state='draft'", (who["id"],)).fetchone()[0] >= 10:
                raise Refused("You have 10 unsent requests. Send or cancel one first.")
            number = db.execute("INSERT INTO requests(kind,person) VALUES(?,?)", (k["name"], who["id"])).lastrowid
            note(db, who["name"], through, "started", number, k["name"])
        sets = {**fields, "kind": k["name"], "more": json.dumps({**(json.loads(r["more"]) if r else {}), **extra}, ensure_ascii=False)}
        if not db.execute(f"UPDATE requests SET {', '.join(f + '=?' for f in sets)} WHERE id=? AND state='draft'", (*sets.values(), number)).rowcount:
            raise Refused("That request was sent in the meantime.")
    return store.one("SELECT * FROM requests WHERE id=?", number)


def send(who, through, number):
    need_wording()
    r = store.one("SELECT * FROM requests WHERE id=? AND person=?", number, who["id"])
    if not r or r["state"] != "draft":
        raise Refused(f"Request {number} is already {r['state']}." if r else f"There is no request {number} of yours.")
    if missing(r):
        raise Refused(f"Still missing: {', '.join(missing(r))}.")
    against, firm = problems(r), kind(r["kind"])["firm"]
    if against and firm:
        raise Refused(f"This can't be sent: {'; '.join(against)}.")
    approver, extra = route(r), notes_for_approver(r)
    with store.change() as db:
        same = db.execute("""SELECT id FROM requests WHERE person=? AND id<>? AND kind=? AND ((start IS NOT NULL AND state IN ('waiting','approved') AND start<=? AND end>=?)
            OR (start IS NULL AND state='waiting' AND amount IS ? AND what=?))""", (who["id"], number, r["kind"], r["end"], r["start"], r["amount"], r["what"])).fetchone()
        if same:
            raise Refused(f"You already have request {same['id']} for this.")
        # Only what was checked above may go out: the row must not have changed since.
        if not db.execute("UPDATE requests SET state='waiting', approver=?, sent=?, notes=? WHERE id=? AND state='draft' AND what=? AND start IS ? AND end IS ? AND amount IS ? AND receipt=? AND more=?",
                          (approver["id"], time.time(), "; ".join(against), number, r["what"], r["start"], r["end"], r["amount"], r["receipt"], r["more"])).rowcount:
            raise Refused("The request just changed. Look at it again, then send it.")
        note(db, who["name"], through, "sent", number, f"{summary(r)}; for {approver['name']}; {r['what']}")
        say(db, approver, "to the approver", number, n=number, name=who["name"], summary=summary(r), what=r["what"], notes=extra)
        refresh_reminder(db, approver["id"])
    return f"Request {number} went to {approver['name']}: {summary(r)}."


def decide(who, through, number, approve, reason=""):
    """Only the approver named on the request, only once, and never the person who asked."""
    reason = re.sub(r"\s+", " ", reason).strip()[:500]
    with store.change() as db:
        r = db.execute("SELECT * FROM requests WHERE id=?", (number,)).fetchone()
        if not r or r["approver"] != who["id"] or r["person"] == who["id"]:
            raise Refused(f"There is no request {number} for you to decide.")
        if r["state"] != "waiting":
            raise Refused(f"Request {number} is already {r['state']}.")
        if not approve and not reason:
            raise Refused("Say why, in a few words. The person who asked will see it.")
        state = "approved" if approve else "declined"
        db.execute("UPDATE requests SET state=?, decided=?, reason=? WHERE id=? AND state='waiting'", (state, time.time(), reason, number))
        note(db, who["name"], through, state, number, reason)
        asker = db.execute("SELECT * FROM people WHERE id=?", (r["person"],)).fetchone()
        say(db, asker, "to the person who asked", number, n=number, summary=summary(r), decision=state, approver=who["name"],
            day=day(str(datetime.now(clock.zone(clock.local_zone())).date())), reason=f' They said: "{reason}"' if reason else "")
        refresh_reminder(db, who["id"])
    return f"Request {number} from {asker['name']} ({summary(r)}) is {state}. I'm telling them."


def cancel(who, through, number):
    with store.change() as db:
        r = db.execute("SELECT * FROM requests WHERE id=? AND person=?", (number, who["id"])).fetchone()
        if not r or r["state"] not in ("draft", *OPEN):
            raise Refused(f"Request {number} is already {r['state']}." if r else f"There is no request {number} of yours.")
        db.execute("UPDATE requests SET state='cancelled' WHERE id=?", (number,))
        note(db, who["name"], through, "cancelled", number, f"it was {r['state']}")
        if r["state"] != "draft":
            say(db, db.execute("SELECT * FROM people WHERE id=?", (r["approver"],)).fetchone(), "when a request is cancelled", number, n=number, name=who["name"], summary=summary(r))
            refresh_reminder(db, r["approver"])
    return f"Request {number} is cancelled."


def status(who):
    lines = []
    for r in store.rows("SELECT * FROM requests WHERE person=? ORDER BY id DESC LIMIT 15", who["id"]):
        approver = by_id(r["approver"])
        text = {"draft": "not sent yet" + (f", missing {', '.join(missing(r))}" if missing(r) else ""), "waiting": f"waiting for {approver['name'] if approver else ''}", "cancelled": "cancelled"}.get(r["state"])
        text = text or f"{r['state']} by {approver['name']} on {datetime.fromtimestamp(r['decided']):%Y-%m-%d %H:%M}" + (f', "{r["reason"]}"' if r["reason"] else "")
        lines.append(f"{r['id']}. {summary(r)}: {text}")
    return "\n".join(lines) or "No requests yet."
