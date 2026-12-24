"""Event Host's tools. events.py keeps the places and the messages."""
import hashlib
import secrets
import time
import typing
from datetime import date, datetime

from kit import clock, mcp, people, store
from kit.mcp import Refused, tool

import events
from events import event, invited, people_count, when

for name in ("remind", "schedule_work", "scheduled", "unschedule"):  # this app plans its own messages
    mcp.TOOLS.pop(name, None)
WORDS = "amber apple beach birch cedar cherry cloud coral daisy delta ember fern garden harbor hazel indigo ivory jasmine lemon lilac lotus maple meadow mint ocean olive orchid pearl pebble pine plum river robin rose saffron sage sky spruce star summer sunny tulip violet willow".split()


# --- For guests

@tool
def invitation(word: str = "", number: int = 0) -> str:
    """What this chat may know about the event: when, where, and everything the host said guests may be told. Call it before answering any question about the event. word: the word from the invitation, when they give one."""
    e = invited(number, word)
    lines = [f"Event {e['id']}: {e['title']}", when(e), e["place"], e["details"]] if e["state"] == "open" else [f"{e['title']} on {when(e)} is cancelled."]
    if e["state"] == "open":
        lines.append(f"Each guest can bring up to {e['plus_ones']} more." if e["plus_ones"] else "No plus-ones.")
        lines += [f"Please answer by {e['answer_by']}."] if e["answer_by"] else []
        lines += [f"{f['topic']}: {f['answer']}" for f in store.rows("SELECT * FROM facts WHERE event=? ORDER BY topic", e["id"])]
        mine = store.rows("SELECT * FROM guests WHERE event=? AND ref=?", e["id"], people.here())
        lines.append("This chat's answers:\n" + "\n".join(map(own, mine)) if mine else "This chat hasn't answered yet.")
        for d in store.rows("SELECT * FROM drafts WHERE event=? AND state='sent' AND question IS NULL ORDER BY sent DESC LIMIT 3", e["id"]) if mine else []:
            if any(g["state"] in events.AUDIENCES[d["audience"]] for g in mine):
                lines.append(f"The host wrote on {datetime.fromtimestamp(d['sent']):%d %b}: {d['text']}")
    return "\n".join(x for x in lines if x)


def own(g):
    state = {"going": "coming", "waiting": "on the waiting list", "maybe": "maybe", "no": "not coming"}[g["state"]]
    return f"- {g['name']}: {state}" + (f", {people_count(g['party'])}" if g["state"] != "no" else "") + (f", with {g['with_']}" if g["with_"] else "") + (f", food: {g['food']}" if g["food"] else "")


@tool
def rsvp(name: str, coming: typing.Literal["yes", "no", "maybe"], plus_ones: int = -1, companions: str = "", dietary: str = "", another_person: bool = False, number: int = 0) -> str:
    """Save or change a guest's answer. plus_ones: extra people, leave it out to keep what it was. companions: their names. dietary: food needs of the whole party, "none" to clear.
    another_person: true only when this chat answers for one more guest, as in a family or group chat. Tell them exactly whether they have a place or are on the waiting list."""
    g = events.answer(invited(number), people.here(), name, coming, plus_ones, companions, dietary, another_person)
    text = "Saved. " + own(g)[2:]
    if g["state"] == "waiting":
        text += "\nIt's full right now. Places go to the list in order, and I write to them here if one opens up. This is not a place yet."
    return text


@tool
def who_is_coming(number: int = 0) -> str:
    """Names of the guests who said yes, only if the host allows guests to see them."""
    e = invited(number)
    if not e["show_names"]:
        raise Refused("The host keeps the guest list private.")
    return "Coming: " + (", ".join(g["name"] for g in store.rows("SELECT name FROM guests WHERE event=? AND state='going' ORDER BY name", e["id"])) or "nobody yet") + "."


@tool
def ask_host(question: str, number: int = 0) -> str:
    """Pass a guest's question to the host when the invitation doesn't answer it. Ask the guest first. question: in the guest's own words, because it is quoted back to them."""
    e, ref = invited(number), people.here()
    if not question.strip() or len(question) > 500:
        raise Refused("Keep the question under 500 characters.")
    with store.change() as db:
        if db.execute("SELECT count(*) FROM questions WHERE ref=? AND open=1", (ref,)).fetchone()[0] >= events.QUESTIONS_PER_CHAT:
            raise Refused("The host still has your earlier questions.")
        q = db.execute("INSERT INTO questions(event,ref,text) VALUES(?,?,?)", (e["id"], ref, question.strip())).lastrowid
        host = db.execute("SELECT ref FROM kit_owner LIMIT 1").fetchone()
        if host:
            names = ", ".join(g["name"] for g in db.execute("SELECT name FROM guests WHERE event=? AND ref=?", (e["id"], ref))) or "somebody new"
            events.queue(db, e["id"], host["ref"], f'Question {q} about {e["title"]}, from {names}:\n"{question.strip()}"\nTell me what to answer.')
    return "Passed on. The answer comes here, once the host has given one."


@tool
def forget_me(number: int = 0) -> str:
    """Delete everything this chat gave for an event, after they said they want that. Their place goes to the next person."""
    e, ref = invited(number), people.here()
    with store.change() as db:
        for table in ("guests", "questions", "visits"):
            db.execute(f"DELETE FROM {table} WHERE event=? AND ref=?", (e["id"], ref))
        events.fill(db, e["id"])
    return "Deleted."


# --- For the host

@tool
def create_event(title: str, starts: str, place: str, ends: str = "", details: str = "", places: int = 0, plus_ones: int = 0, answer_by: str = "", show_names: bool = False, need_word: bool = False) -> str:
    """Host only: write down an event. Nobody sees it until open_event. starts, ends: 2027-01-31T19:00. places: the most people in all, 0 for no limit. plus_ones: how many each guest may bring. answer_by: 2027-01-20.
    show_names: guests may see who is coming. need_word: only people with the invitation word see the event. Pass only what the host said, and ask for places and plus-ones if they didn't."""
    people.need_owner()
    v = checked(dict(title=title, starts=starts, ends=ends, place=place, details=details, places=places or None, plus_ones=plus_ones, answer_by=answer_by, show_names=int(show_names), need_word=int(need_word)))
    if datetime.fromisoformat(v["starts"]) < events.now():
        raise Refused("That date is in the past. Check the year.")
    with store.change() as db:
        used = {r["word"] for r in db.execute("SELECT word FROM events")}
        word = next(w for w in iter(lambda: secrets.choice(WORDS) + secrets.choice(WORDS) + str(secrets.randbelow(90) + 10), None) if w not in used)
        number = db.execute(f"INSERT INTO events({','.join(v)},word) VALUES({','.join('?' * len(v))},?)", (*v.values(), word)).lastrowid
    return about(event(number)) + "\nNot open yet: add facts guests may ask about (parking, dress, gifts, children), then open_event."


def checked(v):
    for field in ("title", "place"):
        if field in v and not v[field].strip():
            raise Refused(f"The event needs a {field}.")
    if "starts" in v:
        v["starts"] = events.moment(v["starts"], "start")
    if v.get("ends"):
        v["ends"] = events.moment(v["ends"], "end")
    if v.get("ends") and v.get("starts") and v["ends"] <= v["starts"]:
        raise Refused("It ends before it starts.")
    if v.get("answer_by"):
        try:
            v["answer_by"] = str(date.fromisoformat(v["answer_by"]))
        except ValueError:
            raise Refused("Give the last day to answer such as 2027-01-20.") from None
    if (v.get("places") or 0) < 0 or not 0 <= v.get("plus_ones", 0) <= 20 or any(isinstance(x, str) and len(x) > 1500 for x in v.values()):
        raise Refused("Places can't be negative, plus-ones go up to 20, and texts up to 1500 characters.")
    return v


def about(e):
    return (f"Event {e['id']}: {e['title']}, {e['state']}\n{when(e)}\n{e['place']}\n{e['details'] or 'No details yet.'}\nPlaces: {e['places'] or 'no limit'}. Plus-ones: {e['plus_ones']}. Answer by: {e['answer_by'] or 'no date'}."
            f"\nGuests {'can' if e['show_names'] else 'cannot'} see who is coming. Invitation word: {e['word']}{' (guests need it to see the event)' if e['need_word'] else ' (only needed when several events are open)'}.")


def opening(e):
    invite = f"You're invited: {e['title']}\n{when(e)}\n{e['place']}" + (f"\n{e['details']}" if e["details"] else "") + (f"\nPlease answer by {e['answer_by']}." if e["answer_by"] else "") + f"\nMessage me here to answer. Your invitation word is {e['word']}."
    opened = events.PLACE_OPENED.format(name="NAME", title=e["title"], party="2 people", when=when(e), place=e["place"])
    return invite, opened, hashlib.sha256((invite + opened).encode()).hexdigest()[:6]


@tool
def open_event(number: int = 0, approve: str = "") -> str:
    """Host only: first shows the invitation to share and the one message I send by myself, when a place opens up for someone waiting. After the host said yes to both, call it again with approve set to the mark it returned: then guests can answer."""
    e = event(number)
    invite, opened, mark = opening(e)
    if e["state"] != "draft":
        return f"It is {e['state']}. The invitation to share:\n\n{invite}"
    if approve != mark:
        return f"The invitation, for the host to share:\n\n{invite}\n\nSent by itself when a place opens up for someone waiting:\n\n{opened}\n\nMark: {mark}"
    with store.change() as db:
        db.execute("UPDATE events SET state='open' WHERE id=? AND state='draft'", (e["id"],))
    return "Guests can answer now. Share the invitation together with the way to reach me, such as the web link or your WhatsApp number." + (" Only people who give the word can see the event." if e["need_word"] else " The word is only needed when you have more than one event.")


@tool
def set_fact(topic: str, answer: str, number: int = 0) -> str:
    """Host only: something guests may be told, such as parking or dress. An empty answer removes it."""
    e = event(number)
    if not topic.strip() or len(topic) > 80 or len(answer) > 1000:
        raise Refused("Give a short topic and an answer up to 1000 characters.")
    with store.change() as db:
        db.execute("DELETE FROM facts WHERE event=? AND topic=?", (e["id"], topic.strip()))
        if answer.strip():
            db.execute("INSERT INTO facts VALUES(?,?,?)", (e["id"], topic.strip(), answer.strip()))
    return "Saved." if answer.strip() else "Removed."


@tool
def change_event(number: int = 0, title: str = "", starts: str = "", ends: str = "", place: str = "", details: str = "", places: int = -1, plus_ones: int = -1, answer_by: str = "", show_names: typing.Optional[bool] = None, need_word: typing.Optional[bool] = None) -> str:
    """Host only: change what was given; leave out the rest. places 0 means no limit. When the title, time or place of an open event changes, it returns a message for the guests: show it, and send it only after the host's yes with approve_message."""
    e = event(number)
    v = {k: x for k, x in dict(title=title, starts=starts, ends=ends, place=place, details=details, answer_by=answer_by).items() if x}
    v.update({k: x for k, x in (("places", places), ("plus_ones", plus_ones)) if x >= 0})
    v.update({k: int(x) for k, x in (("show_names", show_names), ("need_word", need_word)) if x is not None})
    if not v:
        raise Refused("Say what to change.")
    if starts and e["ends"] and not ends:  # keep how long it lasts
        length = datetime.fromisoformat(e["ends"]) - datetime.fromisoformat(e["starts"])
        v["ends"] = (datetime.fromisoformat(events.moment(starts, "start")) + length).isoformat(timespec="minutes")
    v = checked({"starts": e["starts"], **v})
    v.update({"places": v["places"] or None} if "places" in v else {})
    if e["state"] == "cancelled":
        raise Refused("That event is cancelled.")
    draft = back = None
    with store.change() as db:
        if v.get("places") and v["places"] < events.taken(db, e["id"]):
            raise Refused(f"{people_count(events.taken(db, e['id']))} already have a place. Remove guests first.")
        db.execute(f"UPDATE events SET {', '.join(k + '=?' for k in v)} WHERE id=?", (*v.values(), e["id"]))
        new = db.execute("SELECT * FROM events WHERE id=?", (e["id"],)).fetchone()
        if e["state"] == "open" and any(new[k] != e[k] for k in ("title", "starts", "ends", "place")):
            back = events.unplan(db, e["id"])
            db.execute("UPDATE drafts SET state='dropped' WHERE event=? AND state='draft' AND audience='everyone' AND text LIKE 'A change to %'", (e["id"],))
            draft = write(db, e["id"], f"A change to {e['title']}: it is now {'called ' + new['title'] + ', ' if new['title'] != e['title'] else ''}{when(new)}, {new['place']}. Your answer stays as it was. If you can't come any more, please tell me.", "everyone")
        events.fill(db, e["id"])
    text = about(event(e["id"]))
    if draft:
        text += f"\n\nGuests don't know yet. {shown(draft)}"
    if back:
        text += f"\nPlanned reminders {', '.join(map(str, back))} are on hold, because their words may be out of date. Read them again and approve them, or write new ones."
    return text


def write(db, number, text, audience, question=None, send_at=None):
    return db.execute("INSERT INTO drafts(event,text,audience,question,send_at) VALUES(?,?,?,?,?)", (number, text, audience, question, send_at)).lastrowid


def shown(number):
    d = store.one("SELECT * FROM drafts WHERE id=?", number)
    to = "the person who asked" if d["question"] else {"going": "guests who are coming", "waiting": "the waiting list", "everyone": "everyone who is coming, waiting or unsure"}[d["audience"]]
    at = f", on {datetime.fromtimestamp(d['send_at'], clock.zone(clock.local_zone())):%a %Y-%m-%d %H:%M}" if d["send_at"] else ""
    return f"Message {number}, to {to}{at}, not approved yet:\n\n{d['text']}"


def short(text):
    if not text.strip() or len(text) > 1500:
        raise Refused("Write the message, up to 1500 characters.")
    return text.strip()


@tool
def write_message(text: str, audience: typing.Literal["going", "waiting", "everyone"] = "going", send_at: str = "", number: int = 0) -> str:
    """Host only: prepare a message to guests, or a reminder with send_at (2027-01-30T18:00). Nothing is sent. Show the host the exact words, then use approve_message after their yes."""
    e = event(number)
    at = None
    if send_at:
        at = datetime.fromisoformat(events.moment(send_at, "time")).replace(tzinfo=clock.zone(clock.local_zone())).timestamp()
        if not time.time() < at < datetime.fromisoformat(e["starts"]).replace(tzinfo=clock.zone(clock.local_zone())).timestamp():
            raise Refused("A reminder goes out after now and before the event starts.")
    if e["state"] == "draft":
        raise Refused("Open the event first.")
    with store.change() as db:
        draft = write(db, e["id"], short(text), audience, None, at)
    return shown(draft)


@tool
def answer_question(question: int, text: str, save_as: str = "") -> str:
    """Host only: prepare the answer to a guest's question in the host's words. save_as: a topic, when every guest may be told the same. Show it, then approve_message after the host's yes."""
    people.need_owner()
    q = store.one("SELECT * FROM questions WHERE id=? AND open=1", question)
    if not q:
        raise Refused(f"There is no open question {question}.")
    if save_as:
        set_fact(save_as, text, q["event"])
    with store.change() as db:
        db.execute("UPDATE drafts SET state='dropped' WHERE question=? AND state='draft'", (question,))
        draft = write(db, q["event"], f'You asked: "{q["text"]}"\n{short(text)}', "everyone", question)
    return shown(draft)


@tool
def approve_message(message: int) -> str:
    """Host only: send a prepared message, or plan it if it has a time. Only after the host saw these exact words and said yes to them."""
    people.need_owner()
    d = store.one("SELECT * FROM drafts WHERE id=?", message)
    if not d or d["state"] not in ("draft", "planned"):
        raise Refused(f"Message {message} was already {d['state']}." if d else f"There is no message {message}.")
    if d["send_at"] and d["send_at"] > time.time():
        if d["state"] == "planned":
            raise Refused("That reminder is already planned.")
        with store.change() as db:
            job = db.execute("INSERT INTO kit_jobs(ref,kind,body,next,zone,created) VALUES(?,'ask',?,?,?,?)", (people.here(), f"Call send_reminder with message {message}. If it works, answer exactly {clock.QUIET}. If it fails, answer with its reason.",
                             d["send_at"], clock.local_zone(), time.time())).lastrowid
            if not db.execute("UPDATE drafts SET state='planned', job=? WHERE id=? AND state='draft'", (job, message)).rowcount:
                raise Refused("That message just changed.")
        return "Planned. It goes to whoever fits at that time. If the time or place changes before that, I hold it back and ask you again."
    return sent(d)


def sent(d, by_clock=False):
    with store.change() as db:
        chats, last, silent = events.send_draft(db, d, by_clock)
    text = f"On its way to {chats} chat{'' if chats == 1 else 's'}."
    if last > time.time() + 90:
        text += f" CatalEx limits how many messages I start, so the last one goes out around {datetime.fromtimestamp(last):%a %H:%M}."
    return text + (" Guests you added yourself have no chat here, so tell them yourself." if silent else "")


@tool
def send_reminder(message: int) -> str:
    """Only for scheduled work: send an approved reminder when its time has come."""
    people.need_owner()
    d = store.one("SELECT d.*, e.state AS event_state FROM drafts d JOIN events e ON e.id=d.event WHERE d.id=?", message)
    if not d or d["state"] != "planned" or d["event_state"] != "open":
        raise Refused(f"Reminder {message} isn't approved for sending.")
    if d["send_at"] > time.time() + 60:
        raise Refused("It isn't time yet.")
    return sent(d, by_clock=True)


@tool
def drop_message(message: int) -> str:
    """Host only: throw away a prepared or planned message."""
    people.need_owner()
    with store.change() as db:
        d = db.execute("SELECT * FROM drafts WHERE id=? AND state IN ('draft','planned')", (message,)).fetchone()
        if not d:
            raise Refused(f"There is no unsent message {message}.")
        db.execute("DELETE FROM kit_jobs WHERE id=?", (d["job"],))
        db.execute("UPDATE drafts SET state='dropped', job=NULL WHERE id=?", (message,))
    return f"Message {message} is gone."


@tool
def headcount(number: int = 0) -> str:
    """Host only: the numbers right now, food needs, open questions, unsent messages, and guests a message didn't reach."""
    e = event(number)
    guests = store.rows("SELECT * FROM guests WHERE event=? ORDER BY since", e["id"])
    count = {s: [g for g in guests if g["state"] == s] for s in ("going", "waiting", "maybe", "no")}
    total = {s: sum(g["party"] for g in v) for s, v in count.items()}
    lines = [about(e), f"\nComing: {people_count(total['going'])} in {len(count['going'])} answers" + (f", {e['places'] - total['going']} places left" if e["places"] else "")
             + f". Waiting: {total['waiting']}. Maybe: {total['maybe']}. Not coming: {len(count['no'])}."]
    food = [f"- {g['name']} ({people_count(g['party'])}): {g['food']}" for g in count["going"] if g["food"]]
    lines += ["Food needs:", *food] if food else []
    lines += [f'Question {q["id"]}: "{q["text"]}"' for q in store.rows("SELECT * FROM questions WHERE event=? AND open=1", e["id"])]
    for d in store.rows("SELECT * FROM drafts WHERE event=? AND state IN ('draft','planned') ORDER BY id", e["id"]):
        late = d["state"] == "planned" and d["send_at"] < time.time() - 900
        lines.append(f"Reminder {d['id']} should have gone out already. Approve it again to send it now, or drop it." if late else f"Message {d['id']} is {'planned' if d['state'] == 'planned' else 'not approved yet'}: {d['text'][:80]}")
    lines += [f"Didn't reach {b['name']}: {b['note']}" for b in events.undelivered(e["id"])]
    return "\n".join(lines)


@tool
def guest_list(number: int = 0) -> str:
    """Host only: every guest with their number, answer, party and food needs."""
    e = event(number)
    return "\n".join(f"{g['id']}. {own(g)[2:]}{', added by you' if g['ref'] == events.BY_HOST else ''}" for g in store.rows("SELECT * FROM guests WHERE event=? ORDER BY state, since", e["id"])) or "Nobody has answered yet."


@tool
def add_guest(name: str, plus_ones: int = 0, companions: str = "", dietary: str = "", coming: typing.Literal["yes", "no", "maybe"] = "yes", number: int = 0) -> str:
    """Host only: add or change a guest who told the host directly. They count for the places, but I can't write to them."""
    g = events.answer(event(number), events.BY_HOST, name, coming, plus_ones, companions, dietary, True, by_host=True)
    return "Saved. " + own(g)[2:]


@tool
def remove_guest(guest: int) -> str:
    """Host only: take a guest off the list by their number in guest_list. They aren't told. Their places go to the waiting list."""
    people.need_owner()
    with store.change() as db:
        g = db.execute("SELECT * FROM guests WHERE id=?", (guest,)).fetchone()
        if not g:
            raise Refused(f"There is no guest {guest}.")
        db.execute("DELETE FROM guests WHERE id=?", (guest,))
        events.fill(db, g["event"])
    return f"{g['name']} is off the list."


@tool
def cancel_event(number: int) -> str:
    """Host only: call the event off, after they confirmed. It returns the message for the guests, which still needs the host's yes."""
    e = event(number)
    if e["state"] != "open":
        raise Refused(f"That event is {e['state']}.")
    with store.change() as db:
        db.execute("UPDATE events SET state='cancelled' WHERE id=?", (e["id"],))
        events.unplan(db, e["id"])
        db.execute("UPDATE drafts SET state='dropped' WHERE event=? AND state='draft'", (e["id"],))
        draft = write(db, e["id"], f"{e['title']} on {when(e)} is cancelled. Sorry about that, and thank you for answering.", "everyone")
    return f"{e['title']} is cancelled. Guests don't know yet. {shown(draft)}"


@tool
def delete_event(number: int, title: str) -> str:
    """Host only: delete an event and everything guests gave, for good. title: as the host typed it to confirm."""
    e = event(number)
    if title.strip().lower() != e["title"].lower():
        raise Refused(f"To delete it, the host has to type its title: {e['title']}")
    with store.change() as db:
        events.unplan(db, e["id"])
        for o in db.execute("SELECT o.job, o.ref FROM outbox o JOIN kit_jobs j ON j.id=o.job AND j.ref=o.ref AND j.next=o.at WHERE o.event=?", (e["id"],)).fetchall():
            db.execute("DELETE FROM kit_jobs WHERE id=?", (o["job"],))
        db.execute("DELETE FROM events WHERE id=?", (e["id"],))
    return f"{e['title']} and its guest list are deleted."


@tool
def message_limits(per_hour: int, per_day: int) -> str:
    """Host only: how many messages I may start, after the host raised the same limits in CatalEx (Settings, Limits, Sends without being asked). 18 and 95 suit CatalEx's usual limits."""
    people.need_owner()
    if not (1 <= per_hour <= 1000 and per_hour <= per_day <= 10000):
        raise Refused("Give sensible numbers, such as 100 an hour and 500 a day.")
    store.setting("per_hour", per_hour)
    store.setting("per_day", per_day)
    return f"Up to {per_hour} an hour and {per_day} a day."


if __name__ == "__main__":
    mcp.serve("event-host")
