"""Event Host's records and rules: events, guests, places, messages."""
import re
import time
from datetime import datetime

from kit import clock, people, store
from kit.mcp import Refused

NAMES_PER_CHAT, QUESTIONS_PER_CHAT = 12, 5
BY_HOST = "by-host"  # guests the host added, who have no chat here

store.tables("""
CREATE TABLE IF NOT EXISTS events(
  id INTEGER PRIMARY KEY AUTOINCREMENT, title TEXT NOT NULL, starts TEXT NOT NULL, ends TEXT NOT NULL DEFAULT '', place TEXT NOT NULL, details TEXT NOT NULL DEFAULT '', places INTEGER, plus_ones INTEGER NOT NULL DEFAULT 0,
  answer_by TEXT NOT NULL DEFAULT '', show_names INTEGER NOT NULL DEFAULT 0, word TEXT NOT NULL UNIQUE, need_word INTEGER NOT NULL DEFAULT 0, state TEXT NOT NULL DEFAULT 'draft' CHECK(state IN ('draft','open','cancelled')));
CREATE TABLE IF NOT EXISTS facts(event INTEGER NOT NULL REFERENCES events(id) ON DELETE CASCADE, topic TEXT NOT NULL COLLATE NOCASE, answer TEXT NOT NULL, PRIMARY KEY(event, topic));
CREATE TABLE IF NOT EXISTS visits(event INTEGER NOT NULL REFERENCES events(id) ON DELETE CASCADE, ref TEXT NOT NULL, PRIMARY KEY(event, ref));
CREATE TABLE IF NOT EXISTS guests(
  id INTEGER PRIMARY KEY AUTOINCREMENT, event INTEGER NOT NULL REFERENCES events(id) ON DELETE CASCADE, ref TEXT NOT NULL, name TEXT NOT NULL COLLATE NOCASE, state TEXT NOT NULL CHECK(state IN ('going','waiting','maybe','no')),
  party INTEGER NOT NULL DEFAULT 1, with_ TEXT NOT NULL DEFAULT '', food TEXT NOT NULL DEFAULT '', since REAL NOT NULL, UNIQUE(event, ref, name));
CREATE TABLE IF NOT EXISTS questions(id INTEGER PRIMARY KEY AUTOINCREMENT, event INTEGER NOT NULL REFERENCES events(id) ON DELETE CASCADE, ref TEXT NOT NULL, text TEXT NOT NULL, open INTEGER NOT NULL DEFAULT 1);
CREATE TABLE IF NOT EXISTS drafts(
  id INTEGER PRIMARY KEY AUTOINCREMENT, event INTEGER NOT NULL REFERENCES events(id) ON DELETE CASCADE, text TEXT NOT NULL, audience TEXT NOT NULL, question INTEGER, send_at REAL,
  state TEXT NOT NULL DEFAULT 'draft' CHECK(state IN ('draft','planned','sent','dropped')), job INTEGER, sent REAL);
CREATE TABLE IF NOT EXISTS outbox(id INTEGER PRIMARY KEY AUTOINCREMENT, at REAL NOT NULL, event INTEGER NOT NULL, ref TEXT NOT NULL, job INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS guesses(who TEXT NOT NULL, at REAL NOT NULL);
""")

# Sent by itself when somebody cancels. The host approves these words when opening the event.
PLACE_OPENED = "Good news, {name}: a place opened up at {title}, and it's yours ({party}). {when}, {place}. If you can't come after all, please tell me so the next person can."
AUDIENCES = {"going": ("going",), "waiting": ("waiting",), "everyone": ("going", "waiting", "maybe")}


def now():
    return datetime.now(clock.zone(clock.local_zone())).replace(tzinfo=None)


def moment(text, name="date and time"):
    try:
        found = datetime.fromisoformat(text)
    except ValueError:
        raise Refused(f"Give the {name} such as 2027-01-31T19:00.") from None
    if found.tzinfo or len(text) < 16:
        raise Refused(f"Give the {name} such as 2027-01-31T19:00, in the event's own time.")
    return found.isoformat(timespec="minutes")


def when(e):
    first = datetime.fromisoformat(e["starts"])
    text = f"{first:%A} {first.day} {first:%B %Y}, {first:%H:%M}"
    if e["ends"]:
        last = datetime.fromisoformat(e["ends"])
        text += f" to {last:%H:%M}" if last.date() == first.date() else f" to {last:%A} {last.day} {last:%B}, {last:%H:%M}"
    return text


def over(e):
    return datetime.fromisoformat(e["ends"] or e["starts"]) < now()


def event(number):
    """For the host, who may look at any event."""
    people.need_owner()
    row = store.one("SELECT * FROM events WHERE id=?", number) if number else None
    if row:
        return row
    rows = store.rows("SELECT * FROM events ORDER BY starts")
    coming = [e for e in rows if not over(e) and e["state"] != "cancelled"]
    if not number and len(coming) == 1:
        return coming[0]
    raise Refused("Which event? " + ("; ".join(f"{e['id']}. {e['title']} ({e['state']}), {when(e)}" for e in rows) or "There is none yet."))


def invited(number=0, word=""):
    """The event this chat may know about: one it gave the word for or answered, or the only open one that needs no word."""
    ref = people.here()
    if word:
        found = store.one("SELECT * FROM events WHERE word=? AND state<>'draft'", re.sub(r"\W", "", word).lower())
        with store.change() as db:
            db.execute("DELETE FROM guesses WHERE at<?", (time.time() - 3600,))
            wrong = [r["who"] for r in db.execute("SELECT who FROM guesses")]
            if wrong.count(ref) >= 10 or len(wrong) >= 100:
                raise Refused("Too many wrong words. Try again in an hour.")
            if found:
                db.execute("INSERT OR IGNORE INTO visits VALUES(?,?)", (found["id"], ref))
            else:
                db.execute("INSERT INTO guesses VALUES(?,?)", (ref, time.time()))
        if not found:
            raise Refused("I don't know that invitation word.")
        return found
    known = store.rows("SELECT * FROM events WHERE state<>'draft' AND id IN (SELECT event FROM visits WHERE ref=? UNION SELECT event FROM guests WHERE ref=?) ORDER BY starts", ref, ref)
    public = [e for e in store.rows("SELECT * FROM events WHERE state='open' AND need_word=0") if not over(e)]
    if len(public) == 1 and public[0]["id"] not in [e["id"] for e in known]:
        known.append(public[0])
    fits = [e for e in known if e["id"] == number] if number else [e for e in known if not over(e)] or known[-1:]
    if len(fits) == 1:
        return fits[0]
    if fits:
        raise Refused("Which one? " + "; ".join(f"{e['id']}. {e['title']}" for e in fits))
    raise Refused("I don't know which event you mean. What is the word in your invitation?")

# --- Places

def taken(db, number, but=0):
    return db.execute("SELECT coalesce(sum(party),0) FROM guests WHERE event=? AND state='going' AND id<>?", (number, but)).fetchone()[0]


def fill(db, number):
    """Give free places to the waiting list: first come, first served; a party too big for what is free keeps its turn."""
    e = db.execute("SELECT * FROM events WHERE id=?", (number,)).fetchone()
    if e["state"] != "open" or over(e):
        return
    for g in db.execute("SELECT * FROM guests WHERE event=? AND state='waiting' ORDER BY since, id", (number,)).fetchall():
        if e["places"] is None or taken(db, number) + g["party"] <= e["places"]:
            db.execute("UPDATE guests SET state='going' WHERE id=?", (g["id"],))
            queue(db, number, g["ref"], PLACE_OPENED.format(name=g["name"], title=e["title"], party=people_count(g["party"]), when=when(e), place=e["place"]))


def people_count(n):
    return "1 person" if n == 1 else f"{n} people"


def answer(e, ref, name, coming, plus, with_, food, another, by_host=False):
    """Save one answer. Counting and saving happen in one step, so two people can't take the last place."""
    name = re.sub(r"\s+", " ", name).strip()
    if not re.fullmatch(r"[^\W\d_][\w .'-]{0,59}", name):
        raise Refused("Give the guest's name.")
    if plus < -1 or max(len(with_), len(food)) > 300:
        raise Refused("Give the number of extra people, and keep the rest short.")
    if e["state"] != "open":
        raise Refused(f"{e['title']} is {'cancelled' if e['state'] == 'cancelled' else 'not open for answers yet'}.")
    if datetime.fromisoformat(e["starts"]) < now():
        raise Refused(f"{e['title']} has already started.")
    with store.change() as db:
        e = db.execute("SELECT * FROM events WHERE id=?", (e["id"],)).fetchone()  # as it is now
        mine = db.execute("SELECT * FROM guests WHERE event=? AND ref=? ORDER BY id", (e["id"], ref)).fetchall()
        old = next((g for g in mine if g["name"].lower() == name.lower()), None)
        if not old and mine and not another:
            raise Refused(f"This chat already answered for {', '.join(g['name'] for g in mine)}. Is this about the same person, or somebody else who is coming?")
        if not old and len(mine) >= NAMES_PER_CHAT and not by_host:
            raise Refused("That's as many guests as one chat can add. Ask the host.")
        party = 1 + plus if plus >= 0 else old["party"] if old else 1
        if party - 1 > e["plus_ones"] and not by_host and (not old or party > old["party"]):
            raise Refused(f"Each guest can bring {e['plus_ones']} more at most." if e["plus_ones"] else "This invitation is for one person, without a plus-one.")
        with_ = (with_ or (old["with_"] if old else "")) if party > 1 else ""
        food = "" if food.lower().strip() in ("none", "no") else food or (old["food"] if old else "")
        was, since = (old["state"], old["since"]) if old else (None, time.time())
        state = {"no": "no", "maybe": "maybe"}.get(coming, "going")
        if state == "going":
            if was not in ("going", "waiting") and e["answer_by"] and now().date().isoformat() > e["answer_by"] and not by_host:
                raise Refused(f"Answers closed on {e['answer_by']}. I can pass a question to the host.")
            fits = e["places"] is None or taken(db, e["id"], old["id"] if old else 0) + party <= e["places"]
            if not fits and was == "going":
                raise Refused(f"There's no room for {people_count(party)}. {name} keeps the {old['party']} they have.")
            if not fits:
                state, since = "waiting", old["since"] if was == "waiting" else time.time()
        if old:
            db.execute("UPDATE guests SET state=?, party=?, with_=?, food=?, since=? WHERE id=?", (state, party, with_, food, since, old["id"]))
        else:
            db.execute("INSERT INTO guests(event,ref,name,state,party,with_,food,since) VALUES(?,?,?,?,?,?,?,?)", (e["id"], ref, name, state, party, with_, food, since))
        fill(db, e["id"])
        return db.execute("SELECT * FROM guests WHERE event=? AND ref=? AND name=?", (e["id"], ref, name)).fetchone()


# --- Messages

def queue(db, number, ref, text):
    """Plan one message, spread so CatalEx's hourly and daily limits hold."""
    if ref == BY_HOST:
        return None
    at = time.time()
    for name, usual, span in (("per_hour", 18, 3600), ("per_day", 95, 86400)):
        most = int((db.execute("SELECT value FROM kit_settings WHERE name=?", (name,)).fetchone() or [usual])[0])
        last = db.execute("SELECT at FROM outbox ORDER BY at DESC LIMIT 1 OFFSET ?", (most - 1,)).fetchone()
        at = max(at, last["at"] + span if last else 0)
    job = db.execute("INSERT INTO kit_jobs(ref,kind,body,next,zone,created) VALUES(?,'text',?,?,?,?)", (ref, text[:2900], at, clock.local_zone(), time.time())).lastrowid
    db.execute("INSERT INTO outbox(at,event,ref,job) VALUES(?,?,?,?)", (at, number, ref, job))
    return at


def send_draft(db, d, by_clock):
    """Queue an approved message, once. Returns (chats, when the last goes out, guests without a chat)."""
    if not db.execute("UPDATE drafts SET state='sent', sent=? WHERE id=? AND state IN ('draft','planned')", (time.time(), d["id"])).rowcount:
        raise Refused(f"Message {d['id']} was already sent or dropped.")
    if d["job"] and not by_clock:  # the clock removes a job it is running itself
        db.execute("DELETE FROM kit_jobs WHERE id=?", (d["job"],))
    if d["question"]:
        refs = [r["ref"] for r in db.execute("SELECT ref FROM questions WHERE id=?", (d["question"],))]
        db.execute("UPDATE questions SET open=0 WHERE id=?", (d["question"],))
    else:
        states = AUDIENCES[d["audience"]]
        refs = [r["ref"] for r in db.execute(f"SELECT DISTINCT ref FROM guests WHERE event=? AND state IN ({','.join('?' * len(states))})", (d["event"], *states))]
    times = [queue(db, d["event"], ref, d["text"]) for ref in refs if ref != BY_HOST]
    return len(times), max(times, default=0), BY_HOST in refs


def unplan(db, number):
    """Take back planned reminders whose words may be out of date. Returns their numbers."""
    rows = db.execute("SELECT * FROM drafts WHERE event=? AND state='planned'", (number,)).fetchall()
    for d in rows:
        db.execute("DELETE FROM kit_jobs WHERE id=?", (d["job"],))
        db.execute("UPDATE drafts SET state='draft', job=NULL WHERE id=?", (d["id"],))
    return [d["id"] for d in rows]


def undelivered(number):
    return store.rows("""SELECT DISTINCT g.name, r.note FROM outbox o JOIN kit_runs r ON r.job=o.job AND r.due=o.at JOIN guests g ON g.ref=o.ref AND g.event=o.event
        WHERE o.event=? AND r.state IN ('failed','missed') ORDER BY g.name""", number)
