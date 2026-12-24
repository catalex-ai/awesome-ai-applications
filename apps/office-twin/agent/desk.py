"""Who may know what, and the questions that wait for the owner.

Every fact is on one shelf: "me" (only the owner), "everyone", "group:NAME" or "person:NUMBER".
A colleague's shelves are worked out here from their chat or Slack account, never from what they say.
"""
import re
import time
from datetime import datetime

from kit import clock, library, people, store
from kit.mcp import Refused

store.tables("""
CREATE TABLE IF NOT EXISTS colleagues(id INTEGER PRIMARY KEY AUTOINCREMENT, ref TEXT NOT NULL UNIQUE, name TEXT NOT NULL DEFAULT '', groups TEXT NOT NULL DEFAULT '');
CREATE TABLE IF NOT EXISTS facts(id INTEGER PRIMARY KEY AUTOINCREMENT, shelf TEXT NOT NULL, asked TEXT NOT NULL, text TEXT NOT NULL, day TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS questions(
  id INTEGER PRIMARY KEY AUTOINCREMENT, colleague INTEGER NOT NULL, asked TEXT NOT NULL, reason TEXT NOT NULL DEFAULT '', state TEXT NOT NULL DEFAULT 'waiting',
  answer TEXT NOT NULL DEFAULT '', channel TEXT, ts TEXT, told INTEGER NOT NULL DEFAULT 0, job INTEGER, due REAL, created REAL NOT NULL, UNIQUE(channel, ts));
CREATE TABLE IF NOT EXISTS drafts(id INTEGER PRIMARY KEY AUTOINCREMENT, question INTEGER NOT NULL, said TEXT NOT NULL, words TEXT NOT NULL);
""")
LONG, MOST_EACH, MOST_ALL = 1200, 5, 60
HOLD = {
    "money": r"salar\w*|wages?|pay(?:ing|ment|ments|roll|rise)?|paid|pric\w+|costs?|budgets?|invoices?|refunds?|discounts?|bonus\w*|raise|expenses?|loans?|equity|contracts?|[$€£₹]",
    "a commitment": r"promis\w+|commit(?:ted|ting)? to|commitments?|approv\w+|sign[- ]?off|guarantee\w*|agree[ds]?|confirm\w*|authori[sz]\w+|on (?:his|her|their|your) behalf|"
                    r"(?:can|could|will|would) (?:you|he|she|they|we) (?:attend|join|come|make it|meet|deliver|finish|do it)|book|schedule a|set up a (?:call|meeting)",
    "something personal": r"health\w*|sick|illness|medical|doctor|hospital|family|wife|husband|partner|married|divorc\w+|pregnan\w+|children|kids|religio\w+|politic\w+|home address|"
                          r"phone number|personal (?:number|email)|birthday|how old|dating",
    "something sensitive": r"fired|firing|lay[- ]?offs?|laid off|redundan\w+|resign\w*|quit\w*|promotion|performance review|complain\w*|harass\w*|legal|lawyers?|lawsuit|sued?|"
                           r"passwords?|passcodes?|credentials?|api keys?|confidential|secrets?|merger|acqui\w+|investors?|breach",
}


def held(text):
    """Why a question must go to the owner whatever the notes say, or None."""
    return next((why for why, words in HOLD.items() if re.search(rf"(?<!\w)(?:{words})(?!\w)", text.lower())), None) or (
        "money" if re.search(r"[$€£₹]\s?\d", text) else None)


def owner():
    return store.setting("owner_name") or "the owner"


def today():
    return f"{datetime.now(clock.zone(clock.local_zone())):%Y-%m-%d}"


# --- People

def colleague(ref, name=""):
    """The record for a chat or a Slack account. A name someone gives is kept only until the owner gives them a group."""
    name = " ".join(name.split())[:60]
    with store.change() as db:
        db.execute("INSERT OR IGNORE INTO colleagues(ref,name) VALUES(?,?)", (ref, name))
        if name:
            db.execute("UPDATE colleagues SET name=? WHERE ref=? AND groups=''", (name, ref))
        return db.execute("SELECT * FROM colleagues WHERE ref=?", (ref,)).fetchone()


def by_number(number):
    row = store.one("SELECT * FROM colleagues WHERE id=?", number)
    if not row:
        raise Refused(f"There is no person {number}.")
    return row


def called(person):
    checked = "" if person["ref"].startswith("slack:") else ", name as they gave it"
    return f"{person['name'] or 'someone'} (person {person['id']}{checked})"


def group(name):
    name = " ".join(name.lower().split())
    if not re.fullmatch(r"[a-z0-9][a-z0-9 &-]{1,29}", name) or name in ("me", "only me", "everyone", "nobody", "this person") or re.match(r"person \d", name):
        raise Refused(f"{name!r} can't be a group's name. Use a short plain one, such as sales.")
    return name


def shelf(who):
    who = " ".join(who.lower().split())
    if who in ("me", "only me", "everyone"):
        return who.split()[-1]
    number = re.fullmatch(r"person #?(\d+)", who)
    return f"person:{by_number(int(number[1]))['id']}" if number else f"group:{group(who)}"


def shelves_of(person):
    return ["everyone", f"person:{person['id']}", *(f"group:{g}" for g in person["groups"].split(",") if g)]


def say_shelf(name):
    return {"me": "only you", "everyone": "everyone"}.get(name) or name.replace("group:", "the group ").replace("person:", "person ")


# --- Facts

def add_fact(where, text, asked=""):
    day = today()
    with store.change() as db:
        number = db.execute("INSERT INTO facts(shelf,asked,text,day) VALUES(?,?,?,?)", (where, asked, text, day)).lastrowid
    library.put(where, f"fact/{number}", asked or " ".join(text.split())[:80], text, dated=day)
    return number


def fact(number):
    row = store.one("SELECT * FROM facts WHERE id=?", number)
    if not row:
        raise Refused(f"There is no fact {number}.")
    return row


def drop_fact(number):
    row = fact(number)
    library.remove(row["shelf"], f"fact/{number}")
    with store.change() as db:
        db.execute("DELETE FROM facts WHERE id=?", (number,))
    return row


def find(shelves, question, limit=6):
    numbers = dict.fromkeys(int(p["source"][5:]) for p in library.search(shelves, question, limit * 2))
    rows = [store.one("SELECT * FROM facts WHERE id=?", n) for n in numbers]
    return [r for r in rows if r and r["shelf"] in shelves][:limit]


def every_shelf():
    return [r["shelf"] for r in store.rows("SELECT DISTINCT shelf FROM facts")]


# --- Questions that wait

def question(number, state="waiting"):
    row = store.one("SELECT * FROM questions WHERE id=?", number)
    if not row or (state and row["state"] != state):
        raise Refused(f"There is no waiting question {number}.")
    return row


def message(row, words):
    """The exact message a colleague gets. It always says who is writing."""
    asked = " ".join(row["asked"].split())
    asked = asked if len(asked) <= 200 else asked[:200] + "..."
    return f"This is {owner()}'s assistant. You asked: \"{asked}\"\n{owner()} approved this answer: {words}"


def draft(row, words):
    words = words.strip()
    if not words or len(words) > LONG:
        raise Refused(f"A reply is up to {LONG} characters.")
    with store.change() as db:
        return db.execute("INSERT INTO drafts(question,said,words) VALUES(?,?,?)", (row["id"], words, message(row, words))).lastrowid


def gaps(words):
    """Parts such as [the day] that the owner still has to fill in."""
    return re.findall(r"\[[^\]\n]{1,100}\]", words)


def newest_draft(number):
    return store.one("SELECT * FROM drafts WHERE question=? ORDER BY id DESC LIMIT 1", number)


def owner_chat():
    ref = store.setting("owner_chat")
    if ref and store.one("SELECT 1 FROM kit_owner WHERE ref=?", ref):
        return ref
    row = store.one("SELECT ref FROM kit_owner ORDER BY rowid DESC LIMIT 1")
    return row["ref"] if row else None


def push(db, ref, text):
    """Hand a message to the scheduler, which sends it once within a minute and tries again if CatalEx is busy."""
    due = time.time()
    job = db.execute("INSERT INTO kit_jobs(ref,kind,body,next,zone,created) VALUES(?,'text',?,?,?,?)", (ref, text, due, clock.local_zone(), due)).lastrowid
    return job, due


def hold(person, asked, reason, suggestion):
    asked, reason, suggestion = asked.strip(), " ".join(reason.split())[:200].rstrip("."), suggestion.strip()
    if not asked or len(asked) > LONG or len(suggestion) > LONG:
        raise Refused(f"Give the question, and a reply, in up to {LONG} characters each.")
    same = store.one("SELECT * FROM questions WHERE colleague=? AND asked=? AND state='waiting'", person["id"], asked)
    if same:
        return same, False
    counts = store.one("SELECT count(*) AS everyone, coalesce(sum(colleague=?),0) AS theirs FROM questions WHERE state='waiting'", person["id"])
    if counts["theirs"] >= MOST_EACH or counts["everyone"] >= MOST_ALL:
        raise Refused(f"Too many questions already wait for {owner()}. Say so, and that they will get to the earlier ones first.")
    with store.change() as db:
        number = db.execute("INSERT INTO questions(colleague,asked,reason,created) VALUES(?,?,?,?)", (person["id"], asked, reason, time.time())).lastrowid
    row = question(number)
    if suggestion:
        draft(row, suggestion)
    to = owner_chat()
    if to:
        with store.change() as db:
            push(db, to, notice(row, person))
    return row, True


def notice(row, person):
    text = f"Question {row['id']} from {called(person)}: \"{row['asked']}\"\nWhy I'm asking you: {row['reason'] or 'I was not sure'}."
    suggested = newest_draft(row["id"])
    if suggested and gaps(suggested["said"]):
        text += f"\n\nDraft {suggested['id']} still has gaps for you to fill:\n{suggested['words']}\n\nTell me what goes in the brackets, or what to say instead."
    elif suggested:
        text += f"\n\nDraft {suggested['id']}, exactly as they would get it:\n{suggested['words']}\n\nSay \"send draft {suggested['id']}\", or tell me what to say instead."
    else:
        text += "\n\nTell me what to answer."
    return text[:2950]


def delivery(row):
    """How an approved answer to a chat is doing."""
    if row["channel"]:
        return {"answered": "sent on Slack", "unsure": "Slack didn't confirm it; check the direct message before writing again"}.get(row["state"], row["state"])
    run = store.one("SELECT * FROM kit_runs WHERE job=? AND due=?", row["job"], row["due"])
    state = run["state"] if run else "retry"
    if state in ("retry", "started"):
        return "on its way"
    if state in ("failed", "missed"):
        return "couldn't be delivered there; they see it when they next write to me"
    return "held until they next write" if state == "held" else "sent"


def close_by_owner(db, channel, thread=None):
    """The owner answered on Slack themselves."""
    db.execute("UPDATE questions SET state='closed' WHERE channel=? AND state='waiting' AND (? IS NULL OR ts=?)", (channel, thread, thread))


def need_live_owner():
    people.need_owner()
    if people._acting:  # nobody is there to say yes, and messages may hold instructions
        raise Refused("That needs the owner in a live chat, not a scheduled run.")
