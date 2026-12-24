"""Life Admin's tools: things that run out, renew or need doing, and what they cost.

Long numbers never reach the disk: every text goes through clean() first, which keeps
the last four characters. What was read from a photo or PDF stays unconfirmed, with no
reminders, until the person has checked it."""
import contextlib
import re
import time
from datetime import date, datetime, timedelta
from decimal import Decimal, InvalidOperation
from typing import Literal

import files  # its tool opens attachments
from kit import clock, mcp, people, store
from kit.mcp import Refused, tool

store.tables("""
CREATE TABLE IF NOT EXISTS chats(ref TEXT PRIMARY KEY, last INTEGER NOT NULL DEFAULT 0);
CREATE TABLE IF NOT EXISTS things(
  ref TEXT NOT NULL, n INTEGER NOT NULL, kind TEXT NOT NULL, title TEXT NOT NULL, whose TEXT NOT NULL, due TEXT NOT NULL, every INTEGER NOT NULL, itself INTEGER NOT NULL,
  cost TEXT NOT NULL, currency TEXT NOT NULL, ending TEXT NOT NULL, notes TEXT NOT NULL, days TEXT NOT NULL, checked INTEGER NOT NULL, PRIMARY KEY(ref, n));
CREATE TABLE IF NOT EXISTS nudges(ref TEXT NOT NULL, n INTEGER NOT NULL, job INTEGER NOT NULL, made REAL NOT NULL);
""")
# kind: (days before to remind, what happens on the day)
KINDS = {"document": ([270, 90, 30], "expires"), "insurance": ([30, 7], "runs out"), "warranty": ([30], "ends"), "subscription": ([7, 1], "renews"),
         "vehicle": ([30, 7], "is due"), "home": ([7, 0], "is due"), "other": ([30, 7], "is due")}
Kind = Literal["document", "insurance", "warranty", "subscription", "vehicle", "home", "other"]
MOST, HOUR, LATE = 200, "09:00", 7
clock.MOST = 1500  # one thing can have several reminders, so the kit's 40 is too few here


def clean(text, most=200):
    """Text with every long number cut to its last four characters. Dates and years stay."""
    def cut(found):
        return "ending " + re.sub(r"\W", "", found[0])[-4:]

    def token(found):
        word = found[0]
        digits = sum(c.isdigit() for c in word)
        return cut(found) if digits >= 6 or digits >= 4 and len(word) >= 8 and not re.fullmatch(r"[A-Za-z]+(19|20)\d\d", word) else word
    text = " ".join(text.split())
    dates = r"((?<!\d)(?:(?:19|20)\d\d-\d\d-\d\d|\d{1,2}[/.]\d{1,2}[/.](?:\d{4}|\d\d)|(?:19|20)\d\d[-/](?:19|20)?\d\d)(?!\d|[-/. ]?\d))"
    parts = re.split(dates, text)
    for i in range(0, len(parts), 2):
        parts[i] = re.sub(r"[A-Za-z0-9]*\d[A-Za-z0-9]*", token, re.sub(r"(?<!\w)\d(?:[ ./-]?\d){5,}(?!\w)", cut, parts[i]))
    text = "".join(parts)
    if len(text) > most:
        raise Refused(f"Keep it to {most} characters.")
    return text


def day(text):
    try:
        found = date.fromisoformat(text)
    except ValueError:
        raise Refused("Use a date such as 2027-01-05.") from None
    if not 1950 <= found.year <= 2150:
        raise Refused(f"{text} doesn't look right. Check the year.")
    return found


def today():
    return datetime.now(clock.zone(clock.local_zone())).date()


def months_on(start, months):
    """The same day some months later, or the last day of a shorter month."""
    year, month = divmod(start.year * 12 + start.month - 1 + months, 12)
    last = (date(year + (month + 1) // 12, (month + 1) % 12 + 1, 1) - timedelta(days=1)).day
    return date(year, month + 1, min(start.day, last))


def money(text, currency, ref):
    if not text:
        return "", ""
    try:
        amount = Decimal(text.replace(",", ""))
        if not amount.is_finite() or not 0 <= amount < 10**9:
            raise InvalidOperation
    except InvalidOperation:
        raise Refused("Give the cost as a number, such as 1499 or 9.99.") from None
    if not currency:
        known = store.one("SELECT currency FROM things WHERE ref=? AND currency!='' ORDER BY n DESC LIMIT 1", ref)
        currency = known["currency"] if known else ""
    if not re.fullmatch(r"[A-Za-z]{3}", currency):
        raise Refused("Which currency? Use a code such as INR, USD or EUR.")
    return str(amount.quantize(Decimal("0.01"))), currency.upper()


def find(number):
    thing = store.one("SELECT * FROM things WHERE ref=? AND n=?", people.here(), number)
    if not thing:
        raise Refused(f"There is no {number} in this chat.")
    return thing


def next_due(thing):
    """When it next matters. What renews by itself moves on; the rest stays until someone deals with it."""
    if not thing["due"]:
        return None
    start, n = day(thing["due"]), 0
    if thing["itself"] and thing["every"]:
        while months_on(start, n * thing["every"]) < today():  # from the first date each time, so the 31st stays the 31st
            n += 1
    return months_on(start, n * thing["every"]) if n else start


def name(thing):
    return (f"{thing['whose']}: " if thing["whose"] else "") + thing["title"]


def line(thing):
    due = next_due(thing)
    away = (due - today()).days if due else 0
    parts = [f"{thing['n']}. {name(thing)} ({thing['kind']})"]
    if due:
        verb = KINDS[thing["kind"]][1]
        parts.append(f"{verb} {due:%a} {due}" + (f", {-away} days ago" if away < 0 else ", today" if not away else f", in {away} days"))
    if thing["every"]:
        parts.append(f"every {thing['every']} months" + (" by itself" if thing["itself"] else ""))
    if thing["cost"]:
        parts.append(f"{thing['cost']} {thing['currency']}")
    if thing["ending"]:
        parts.append(f"number ending {thing['ending']}")
    if thing["notes"]:
        parts.append(thing["notes"])
    return " | ".join(parts) + ("" if thing["checked"] else " | NOT CHECKED BY THE PERSON YET, no reminders")


def drop_nudges(db, ref, n):
    for row in db.execute("SELECT * FROM nudges WHERE ref=? AND n=?", (ref, n)).fetchall():
        # A sent reminder's number can be used again, so its birth time must match.
        if db.execute("DELETE FROM kit_jobs WHERE id=? AND ref=? AND created=?", (row["job"], ref, row["made"])).rowcount:
            db.execute("DELETE FROM kit_runs WHERE job=?", (row["job"],))
    db.execute("DELETE FROM nudges WHERE ref=? AND n=?", (ref, n))


def plan(number):
    """Set the thing's reminders again from scratch, and say when they come."""
    thing = find(number)
    due, tz, moments = next_due(thing), clock.zone(clock.local_zone()), {}
    before = [int(d) for d in thing["days"].split(",")] if thing["days"] else KINDS[thing["kind"]][0]
    if thing["itself"] and 0 < thing["every"] < 6 and not thing["days"]:
        before = []  # nobody wants a message every month about a small subscription
    if due and thing["checked"]:
        times = [months_on(due, n * thing["every"]) for n in range(3)] if thing["itself"] and thing["every"] else [due]
        for on in times:
            for days in [*before, *([] if thing["itself"] or not before else [-LATE])]:
                at = datetime.fromisoformat(f"{on - timedelta(days=days)}T{HOUR}").replace(tzinfo=tz)
                verb = KINDS[thing["kind"]][1]
                when = f"was due on {on:%a} {on.day} {on:%b %Y}. Done? Tell me and I'll set the next one" if days < 0 else f"{verb} today" if not days else f"{verb} {'tomorrow' if days == 1 else f'in {days} days'}, on {on:%a} {on.day} {on:%b %Y}"
                if at.timestamp() > time.time():
                    moments[at] = f"Reminder: {name(thing)} {when}." + (f" It costs {thing['cost']} {thing['currency']}." if thing["cost"] and days >= 0 else "")
    with store.change() as db:
        drop_nudges(db, thing["ref"], number)
        for at, text in moments.items():
            made = time.time()
            job = db.execute("INSERT INTO kit_jobs(ref,kind,body,next,zone,created) VALUES(?,'text',?,?,?,?)", (thing["ref"], text, at.timestamp(), tz.key, made)).lastrowid
            db.execute("INSERT INTO nudges VALUES(?,?,?,?)", (thing["ref"], number, job, made))
    if not thing["checked"]:
        return ""
    return "\nReminders at 09:00 on " + ", ".join(f"{at.date()}" for at in sorted(moments)) + "." if moments else "\nNo reminders are set for it."


FIELDS = ("kind", "title", "whose", "due", "every", "itself", "cost", "currency", "ending", "notes", "days")


def ready(new, ref):
    """The given fields as they will be stored."""
    if "due" in new and new["due"]:
        new["due"] = day(new["due"]).isoformat()
    if not 0 <= new.get("every", 0) <= 240:
        raise Refused("every_months is 0 to 240.")
    for field in ("title", "whose", "notes"):
        if field in new:
            new[field] = clean(new[field], 300 if field == "notes" else 100)
    if "ending" in new:
        new["ending"] = re.sub(r"[^A-Za-z0-9]", "", new["ending"])[-4:]
    if new.get("cost"):
        new["cost"], new["currency"] = money(new["cost"], new.get("currency", ""), ref)
    if "days" in new:
        if len(new["days"]) > 6 or not all(0 <= d <= 730 for d in new["days"]):
            raise Refused("remind_days_before is up to six numbers from 0 to 730.")
        new["days"] = ",".join(map(str, new["days"]))
    return new


@tool
def save_thing(kind: Kind, title: str, from_file: bool, due: str = "", whose: str = "", every_months: int = 0, renews_itself: bool = False, cost: str = "", currency: str = "", number_ending: str = "", notes: str = "", remind_days_before: list[int] = []) -> str:
    """Save something. kind: document (passport, licence, visa), insurance, warranty, subscription, vehicle, home (upkeep) or other. from_file is true if any of it was read from a photo or PDF: it then waits for confirm_thing. due (2027-01-05) is when it expires, renews or needs doing. every_months: 12 for yearly, 0 for once. renews_itself for a subscription that charges by itself. cost is for one period. number_ending is only the last 4 characters of an ID, policy or account number, never more. whose: a family member's name, if it isn't the person's own."""
    ref = people.here()
    new = ready({"kind": kind, "title": title, "whose": whose, "due": due, "every": every_months, "itself": renews_itself, "cost": cost, "currency": "", "ending": number_ending, "notes": notes, "days": remind_days_before,
                 **({"currency": currency} if cost else {})}, ref)
    if not new["title"]:
        raise Refused("Give it a name.")
    if renews_itself and not (every_months and due):
        raise Refused("For something that renews by itself I need the next date and how often.")
    with store.change() as db:
        db.execute("INSERT OR IGNORE INTO chats(ref) VALUES(?)", (ref,))
        if db.execute("SELECT count(*) FROM things WHERE ref=?", (ref,)).fetchone()[0] >= MOST:
            raise Refused(f"{MOST} things is the most for one chat. Remove some first.")
        same = [t for t in db.execute("SELECT * FROM things WHERE ref=? AND kind=?", (ref, kind)) if name(t).lower() == name(new).lower()]
        if same:
            raise Refused(f"That is already saved. Use change_thing or done:\n{line(same[0])}")
        n = db.execute("SELECT last+1 FROM chats WHERE ref=?", (ref,)).fetchone()[0]
        db.execute("UPDATE chats SET last=? WHERE ref=?", (n, ref))
        db.execute(f"INSERT INTO things(ref,n,checked,{','.join(FIELDS)}) VALUES(?,?,?{',?' * len(FIELDS)})", (ref, n, int(not from_file), *(new[f] for f in FIELDS)))
    if from_file:
        return "Not confirmed yet. Read these back and ask if they are right, the date above all. Then confirm_thing, or change_thing first:\n" + line(find(n))
    return "Saved. " + line(find(n)) + plan(n)


@tool
def confirm_thing(number: int) -> str:
    """Keep something read from a photo or PDF, after the person has seen the details and said they are right. This sets its reminders."""
    thing = find(number)
    with store.change() as db:
        db.execute("UPDATE things SET checked=1 WHERE ref=? AND n=?", (thing["ref"], number))
    return "Saved. " + line(find(number)) + plan(number)


@tool
def change_thing(number: int, title: str = "", due: str = "", whose: str = "", every_months: int = -1, cost: str = "", currency: str = "", number_ending: str = "", notes: str = "", remind_days_before: list[int] = []) -> str:
    """Correct something by its number. Give only what changes. Reminders follow. If it was renewed or done, use done instead."""
    thing = find(number)
    given = {"title": title, "due": due, "whose": whose, "cost": cost, "ending": number_ending, "notes": notes, "days": remind_days_before}
    new = {k: v for k, v in given.items() if v}
    if every_months >= 0:
        new["every"] = every_months
    if cost:
        new["currency"] = currency or thing["currency"]
    if not new:
        raise Refused("Say what should change.")
    new = ready(new, thing["ref"])
    with store.change() as db:
        db.execute("UPDATE things SET " + ",".join(f"{k}=?" for k in new) + " WHERE ref=? AND n=?", (*new.values(), thing["ref"], number))
    return line(find(number)) + plan(number)


@tool
def done(number: int, on: str = "", next_due: str = "", cost: str = "") -> str:
    """Something was renewed, serviced or done, on a day (today if not given). next_due is the new date if they know it. Otherwise the next one is worked out: upkeep counts from the day it was done, the rest from the old date."""
    thing = find(number)
    if not thing["checked"]:
        raise Refused("Its details aren't confirmed yet.")
    when = day(on) if on else today()
    if next_due:
        new = day(next_due)
    elif thing["every"]:
        new = months_on(when if thing["kind"] in ("home", "vehicle") or not thing["due"] else day(thing["due"]), thing["every"])
    else:
        raise Refused("When does the new one run out? If there is no next time, use forget_things.")
    if new <= when:
        raise Refused(f"The next date would be {new}, which isn't after {when}. Ask for the new date.")
    change = {"due": new.isoformat(), **(ready({"cost": cost, "currency": thing["currency"]}, thing["ref"]) if cost else {})}
    with store.change() as db:
        db.execute("UPDATE things SET " + ",".join(f"{k}=?" for k in change) + " WHERE ref=? AND n=?", (*change.values(), thing["ref"], number))
    return line(find(number)) + plan(number)


def every_thing():
    return store.rows("SELECT * FROM things WHERE ref=?", people.here())


@tool
def things(search: str = "", kind: str = "") -> str:
    """Everything saved here, soonest first, or what matches the words in search or a kind. Use it for "when does my passport expire?"."""
    wanted = search.lower().split()
    found = [t for t in every_thing() if (not kind or t["kind"] == kind) and all(w in f"{name(t)} {t['kind']} {t['notes']}".lower() for w in wanted)]
    return f"Today is {today():%A} {today()}.\n" + ("\n".join(line(t) for t in sorted(found, key=lambda t: (next_due(t) or date.max, t["n"]))) or ("Nothing saved matches." if search or kind else "Nothing is saved yet."))


@tool
def coming_up(days: int = 90) -> str:
    """What is overdue and what comes up in the next days, soonest first, with anything still to confirm and reminders that didn't arrive."""
    if not 1 <= days <= 1100:
        raise Refused("Ask for 1 to 1100 days.")
    found = sorted(((next_due(t), t["n"], t) for t in every_thing() if t["due"]), key=lambda x: x[:2])
    late, soon = [line(t) for d, _, t in found if d < today()], [line(t) for d, _, t in found if today() <= d <= today() + timedelta(days=days)]
    missed = clock.scheduled().partition("\nDidn't arrive:\n")[2]
    return "\n".join([f"Today is {today():%A} {today()}.", *(["Past its date:"] + late if late else []), *([f"In the next {days} days:"] + soon if soon else [f"Nothing in the next {days} days."]), *(["Reminders that didn't arrive:", missed] if missed else [])])


@tool
def yearly_costs() -> str:
    """What the saved things cost in a year, added up exactly for each currency, highest first. One-off costs are apart. Never add up yourself."""
    out, once, waiting = {}, [], []
    for t in every_thing():
        if t["cost"] and not t["checked"]:
            waiting.append(name(t))
        elif t["cost"] and t["every"]:
            out.setdefault(t["currency"], []).append((Decimal(t["cost"]) * 12 / t["every"], name(t), f"{t['cost']} every {t['every']} months"))
        elif t["cost"]:
            once.append(f"{name(t)}: {t['cost']} {t['currency']}")
    lines = []
    for currency, costs in sorted(out.items()):
        total = sum(c[0] for c in costs)
        lines += [f"{currency}: {total:.2f} a year, {total / 12:.2f} a month on average"] + [f"- {title}: {cost:.2f} a year ({basis})" for cost, title, basis in sorted(costs, key=lambda c: (-c[0], c[1]))]
    return "\n".join(lines + (["Once only, not in the total:"] + [f"- {x}" for x in once] if once else []) + ([f"Not counted until the person confirms them: {', '.join(waiting)}"] if waiting else [])) or "No costs are saved."


@tool
def forget_things(numbers: list[int]) -> str:
    """Erase things by their numbers, with their reminders, when someone cancels, sells or no longer wants them kept."""
    if not numbers:
        raise Refused("Say which ones.")
    found, ref = [find(n) for n in dict.fromkeys(numbers)], people.here()
    with store.change() as db:
        db.execute("PRAGMA secure_delete=ON")
        for thing in found:
            drop_nudges(db, ref, thing["n"])
            db.execute("DELETE FROM things WHERE ref=? AND n=?", (ref, thing["n"]))
    with contextlib.closing(store.connect()) as db:
        db.execute("PRAGMA wal_checkpoint(TRUNCATE)")
    return "Erased: " + ", ".join(name(t) for t in found)


@tool
def remind(text: str, when: str = "", at: str = "", days: str = "") -> str:
    """Send this chat other exact words later. Saved things already have their own reminders. Once: when=2027-01-05T09:30. Repeating: at=09:30 and days=mon-fri, "tue,thu" or daily. Check time_now first."""
    return clock.add("text", clean(text, 500), when, at, days)


@tool
def schedule_work(request: str, when: str = "", at: str = "", days: str = "") -> str:
    """Do some work later and send this chat the result, such as a look ahead every Sunday. Write the request as full instructions to yourself. Times as in remind."""
    return clock.add("ask", clean(request, 1000), when, at, days)


if __name__ == "__main__":
    mcp.serve("life-admin")
