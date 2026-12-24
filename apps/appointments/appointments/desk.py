"""Every booking rule. The agents' tools, the website and the CLI change
bookings only through Desk."""
import contextlib
import functools
import secrets
from datetime import date, datetime, time, timedelta, timezone
from zoneinfo import ZoneInfo

from . import files, settings
from .people import People, clean_name
from .settings import Invalid
from .store import Conflict, FileStore, Snapshot, Unavailable, moment, same_booking

PROPOSAL_MINUTES = 30
CUSTOMER_TIMES = 3        # free times a customer sees at once, so nobody can read off the whole day
LOOKUPS_A_DAY = 25
PLACE_MINUTES = 5         # a per-day booking's length on the owner's calendar
UNDO_STEPS = 20
AHEAD = timedelta(days=400)


class Denied(Exception):
    """Not this person's booking, or no such booking."""


def locked(method):
    """Hold the one lock over the whole read, check and write."""
    @functools.wraps(method)
    def run(self, *args, **kwargs):
        with self.open():
            return method(self, *args, **kwargs)
    return run


def current_store():
    if files.read(files.data_dir() / "install.json", {}).get("storage") == "google":
        from .gcal import GoogleStore
        return GoogleStore.connect()
    return FileStore()


def mark(booking):
    """What undo compares, to see whether someone changed the booking since."""
    return [moment(booking[k]).astimezone(timezone.utc).isoformat() for k in ("start", "end")] + [booking["status"], booking["customer"]]


def same(a, b):
    return a["on"] == b["on"] and (a["when"] == b["when"] or not a["on"])


class Desk:
    def __init__(self, store=None, now=None):
        self._store, self._now, self._depth = store, now, 0
        self.people = People()

    # --- the lock, time and small lookups

    @contextlib.contextmanager
    def open(self):
        if self._depth:
            yield self
            return
        with files.lock(files.data_dir() / ".lock"):
            self._depth += 1
            try:
                self.settings = settings.load()
                self.tz = ZoneInfo(self.settings["timezone"])
                self.store = self._store or current_store()
                yield self
            finally:
                self._depth -= 1

    def now(self):
        return (self._now() if self._now else datetime.now(timezone.utc)).astimezone(self.tz)

    def file(self, name):
        return files.data_dir() / name

    def per_day(self):
        return self.settings["mode"] == "per-day"

    def at(self, day, clock):
        return datetime.combine(day, time.fromisoformat(clock), self.tz)

    def hours(self, day):
        return self.at(day, self.settings["hours"][0]), self.at(day, self.settings["hours"][1])

    def later(self, start, minutes):
        """Real minutes later, also across a clock change."""
        return (start.astimezone(timezone.utc) + timedelta(minutes=minutes)).astimezone(self.tz)

    def day(self, text):
        try:
            return date.fromisoformat(str(text)[:10])
        except ValueError:
            raise Invalid("Give the day as YYYY-MM-DD.") from None

    def when(self, text):
        """A start time; without an offset it is in the business's timezone."""
        try:
            value = datetime.fromisoformat(str(text))
        except ValueError:
            raise Invalid("Give the time as YYYY-MM-DDTHH:MM.") from None
        if len(str(text)) <= 10:
            raise Invalid("Give a time as well as the day, as YYYY-MM-DDTHH:MM.")
        value = (value if value.tzinfo else value.replace(tzinfo=self.tz)).astimezone(self.tz)
        if value.astimezone(timezone.utc).astimezone(self.tz).replace(tzinfo=None) != value.replace(tzinfo=None):
            raise Invalid("The clocks change then, so that time doesn't exist.")
        return value

    def say(self, booking):
        start = moment(booking["start"]).astimezone(self.tz)
        day = f"{start:%A} {start.day} {start:%B}"
        return day if booking["mode"] == "per-day" else f"{day} at {start.strftime('%I:%M %p').lstrip('0').lower()}"

    def state(self, booking):
        """What a customer needs to know about a booking: when, or that it's off."""
        start = moment(booking["start"])
        when = start.astimezone(self.tz).date() if booking["mode"] == "per-day" else start.astimezone(timezone.utc)
        return {"when": when.isoformat(), "start": booking["start"], "mode": booking["mode"], "on": booking["status"] != "cancelled"}

    @staticmethod
    def minutes(booking):
        return int((moment(booking["end"]) - moment(booking["start"])).total_seconds() // 60)

    def started(self, booking):
        """A booking for a day can be changed until the business closes."""
        start = moment(booking["start"]).astimezone(self.tz)
        return (self.hours(start.date())[1] if booking["mode"] == "per-day" else start) <= self.now()

    # --- free time

    def open_at(self, start, end):
        s = self.settings
        opening, closing = self.hours(start.date())
        return (start.weekday() in s["days"] and opening <= start and end <= closing
                and not any(start < self.at(start.date(), b) and end > self.at(start.date(), a) for a, b in s["breaks"]))

    def clashes(self, start, end, exclude=None, gap=0):
        pad = timedelta(minutes=gap)
        return [x for x in self.store.busy(start - pad, end + pad, exclude) if x[0] < end + pad and x[1] > start - pad]

    def times(self, day, exclude=None, length=None, avoid=()):
        """Every free time on a day, from opening and again after each break."""
        s, gap = self.settings, timedelta(minutes=self.settings["gap"])
        length = length or s["duration"]
        if day.weekday() not in s["days"]:
            return []
        opening, closing = self.hours(day)
        busy = [*self.store.busy(opening - gap, closing + gap, exclude), *avoid]
        starts = set()
        for begin in [opening, *(self.at(day, b) for _, b in s["breaks"])]:
            while (end := self.later(begin, length)) <= closing:
                if self.open_at(begin, end) and begin > self.now() and not any(a < end + gap and b > begin - gap for a, b in busy):
                    starts.add(begin)
                elif not self.open_at(begin, end):
                    break
                begin = self.later(begin, s["duration"] + s["gap"])
        return sorted(starts)

    def closed(self, day):
        opening, closing = self.hours(day)
        return (day.weekday() not in self.settings["days"] or closing <= self.now()
                or any(b["kind"] == "block" and moment(b["start"]) <= opening and moment(b["end"]) >= closing
                       for b in self.store.between(opening, closing)))

    def day_bookings(self, day, exclude=None):
        start = datetime.combine(day, time(), self.tz)
        return [b for b in self.store.between(start, start + timedelta(days=1))
                if b["kind"] == "booking" and b["id"] != exclude]

    def place(self, day, exclude=None, past_limit=False, avoid=(), joining=0):
        """The next place on a per-day day, or None when it is full or closed."""
        taken = self.day_bookings(day, exclude)
        if self.closed(day) or (len(taken) + joining >= self.settings["per-day"] and not past_limit):
            return None
        opening, closing = self.hours(day)
        busy = self.store.busy(opening, closing, exclude)
        # Places are only how the calendar shows a day, so when they run out,
        # bookings share one. Closed or busy time still can't be used.
        spans = {(moment(b["start"]), moment(b["end"])) for b in taken}
        blocked = [*(x for x in busy if x not in spans), *avoid]
        if not self._works(day, blocked):
            return None
        for full in (busy, blocked):
            start = opening
            while (end := self.later(start, PLACE_MINUTES)) <= closing:
                if self.open_at(start, end) and not any(a < end and b > start for a, b in [*full, *avoid]):
                    return start, end
                start = end
        return None

    def _works(self, day, blocked):
        """Whether any open time is still to come on a day."""
        start, closing = self.hours(day)
        while (end := self.later(start, PLACE_MINUTES)) <= closing:
            if end > self.now() and self.open_at(start, end) and not any(a < end and b > start for a, b in blocked):
                return True
            start = end
        return False

    def last_day(self):
        return self.now().date() + timedelta(days=self.settings["days-ahead"])

    def alternatives(self, near, exclude=None, length=None):
        """A few free times or days close to what was asked."""
        day, found = near.date() if isinstance(near, datetime) else near, []
        today = self.now().date()
        for step in range(self.settings["days-ahead"] + 1):
            for candidate in {day + timedelta(days=step), day - timedelta(days=step)}:
                if today <= candidate <= self.last_day():
                    if self.per_day():
                        found += [candidate.isoformat()] if self.place(candidate, exclude) else []
                    else:
                        found += self.times(candidate, exclude, length)
            if len(found) >= CUSTOMER_TIMES:
                break
        if self.per_day():
            return sorted(found[:CUSTOMER_TIMES])
        anchor = near if isinstance(near, datetime) else self.hours(day)[0]
        return [t.isoformat() for t in sorted(sorted(found, key=lambda t: abs(t - anchor))[:CUSTOMER_TIMES])]

    # --- what customers already know

    def known(self):
        return files.read(self.file("known.json"), {})

    def set_known(self, states):
        """states: booking ID to state, or None to forget it."""
        cutoff = (self.now() - timedelta(days=30)).date().isoformat()
        now = self.now().timestamp()  # when they heard: someone who just did needs no reminder
        states = {k: v and {"at": now} | v for k, v in states.items()}
        kept = {k: v for k, v in (self.known() | states).items() if v and v["start"][:10] >= cutoff}
        files.write(self.file("known.json"), kept)

    def news(self, booking, known=None):
        """One sentence about a change the customer hasn't heard, or None."""
        if booking["kind"] != "booking" or not booking.get("customer"):
            return None
        before, after = (self.known() if known is None else known).get(booking["id"]), self.state(booking)
        word = self.settings["booking-word"]
        soonest = max(moment(booking["start"]), moment(before["start"]) if before else moment(booking["start"]))
        ends = self.at(soonest.astimezone(self.tz).date(), "23:59") if booking["mode"] == "per-day" else soonest
        if ends < self.now() or booking["status"] == "missed":
            return None
        if before is None:
            return f"You have a new {word} on {self.say(booking)}." if after["on"] and booking["by"] == "owner" else None
        if same(before, after):
            return None
        old = self.say(before)
        if not after["on"]:
            return f"Your {word} on {old} has been cancelled."
        if not before["on"]:
            return f"Your {word} on {self.say(booking)} is back on."
        return f"Your {word} on {old} has been moved to {self.say(booking)}."

    def reminder_due(self, booking, known):
        """Once, for someone who last heard of this booking before the reminder time."""
        hours, start = self.settings["reminder-hours"], moment(booking["start"])
        heard = known.get(booking["id"])
        if not hours or booking["kind"] != "booking" or booking["status"] != "confirmed" or not heard:
            return False
        left = start - self.now()
        return timedelta(minutes=30) < left <= timedelta(hours=hours) and heard.get("at", 0) < (start - timedelta(hours=hours)).timestamp()

    # --- saving

    def _save(self, booking, new=False):
        (self.store.insert if new else self.store.update)(booking)
        saved = self.store.get(booking["id"])
        if not saved or not same_booking(saved, booking):
            raise Conflict("I couldn't confirm that the change was saved. Check the booking before trying again.")
        return saved

    # --- customers

    def _mine(self, customer, booking_id=None):
        found = [b for c in self.people.ids(customer) for b in self.store.of_customer(c) if b["kind"] == "booking"]
        if booking_id is None:
            return sorted(found, key=lambda b: moment(b["start"]))
        for booking in found:
            if booking["id"] == booking_id:
                return booking
        raise Denied("That isn't one of this person's bookings.")

    def for_customer(self, booking):
        start = moment(booking["start"]).astimezone(self.tz)
        shown = {"booking_id": booking["id"], "when": self.say(booking), "status": booking["status"]}
        shown |= {"day": start.date().isoformat()} if booking["mode"] == "per-day" else {"start": start.isoformat()}
        return shown | ({"title": booking["title"]} if booking.get("title") else {})

    @locked
    def tell_first(self, customer):
        """Changes this customer hasn't heard; they count as told once returned."""
        known, sentences, told = self.known(), [], {}
        for booking in self._mine(customer):
            sentence = self.news(booking, known)
            if sentence:
                sentences.append(sentence)
                told[booking["id"]] = self.state(booking)
        if told:
            self.set_known(told)
        return sentences

    @locked
    def my_bookings(self, customer):
        recent = self.now() - timedelta(days=30)
        return [self.for_customer(b) for b in self._mine(customer) if moment(b["start"]) > recent]

    @locked
    def my_name(self, customer):
        record = self.people.get(customer)
        return {"name": record.get("name")} if record.get("name") else {"name": None, "suggested_name": record.get("short_name")}

    @locked
    def set_my_name(self, customer, name):
        self.people.set_name(customer, name)
        return {"saved": True, "name": clean_name(name)}

    def _lookup_allowed(self, customer):
        today = self.now().date().isoformat()
        counts = files.read(self.file("lookups.json"), {})
        counts = counts if counts.get("day") == today else {"day": today}
        counts[customer] = counts.get(customer, 0) + 1
        files.write(self.file("lookups.json"), counts)
        return counts[customer] <= LOOKUPS_A_DAY

    def _refuse(self, reason, **more):
        return {"done": False, "reason": reason} | more

    def _ahead(self, customer):
        """A customer's upcoming bookings. Past ones never count."""
        return [b for b in self._mine(customer) if b["status"] == "confirmed" and not self.started(b)]

    @locked
    def free_times(self, customer, day=None, near=None):
        found = self._free_times(customer, day, near)
        ahead = self._ahead(customer)
        if len(ahead) >= self.settings["max-upcoming"]:
            found["most_bookings_reached"] = [self.for_customer(b) for b in ahead]
        return found

    def _free_times(self, customer, day=None, near=None):
        if not self._lookup_allowed(customer):
            return self._refuse("They have checked many times today. Ask them to try again tomorrow or contact the business.")
        wanted = self.when(near) if near and len(str(near)) > 10 else None
        day = wanted.date() if wanted else self.day(day or near) if day or near else None
        if day and day > self.last_day():
            return self._refuse(f"Bookings open {self.settings['days-ahead']} days ahead.", last_day=self.last_day().isoformat())
        if day and day < self.now().date():
            return self._refuse("That day has passed.", alternatives=self.alternatives(self.now().date()))
        if day is None:
            return {"next_free": self.alternatives(self.now().date())}
        if self.per_day():
            room = self.place(day) is not None
            return {"day": day.isoformat(), "has_room": room} | ({} if room else {"alternatives": self.alternatives(day)})
        free = self.times(day)
        shown = sorted(sorted(free, key=lambda t: abs(t - wanted))[:CUSTOMER_TIMES]) if wanted else free[:CUSTOMER_TIMES]
        result = {"day": f"{day:%A} {day.isoformat()}", "free_times": [t.isoformat() for t in shown]}
        if wanted:
            result["requested_time"] = self._why_not(wanted, free) or "free"
        if not free:
            result["alternatives"] = self.alternatives(wanted or day)
        return result

    def _why_not(self, start, free, length=None):
        if start in free:
            return None
        if start <= self.now():
            return "in the past"
        if not self.open_at(start, self.later(start, length or self.settings["duration"])):
            return "outside opening hours"
        return "not available"

    def _customer_target(self, customer, start, moving=None):
        """(start, end) a customer may take, or a refusal."""
        exclude = moving["id"] if moving else None
        day = self.day(start) if self.per_day() else self.when(start).date()
        if day > self.last_day():
            return self._refuse(f"Bookings open {self.settings['days-ahead']} days ahead.", last_day=self.last_day().isoformat())
        mine = [b for b in self._mine(customer) if b["id"] != exclude]
        if not moving:
            recent = [b for b in mine if self.now() - timedelta(days=7) <= moment(b["start"]) and (b["status"] == "missed" or b.get("late"))]
            if len(recent) >= self.settings["missed-limit"]:
                return self._refuse("Because of recent missed bookings, they need to contact the business to book.", phone=self.settings["phone"])
        # Only what's still ahead counts: past bookings never stand in the way.
        ahead = [b for b in mine if b["status"] == "confirmed" and not self.started(b)]
        most = self.settings["max-upcoming"]
        if not moving and len(ahead) >= most:
            return self._refuse(f"They already have {'an upcoming booking' if most == 1 else f'{len(ahead)} upcoming bookings'}, the most allowed at a time. "
                                "They can move or cancel it, or book again once it's over.", upcoming=[self.for_customer(b) for b in ahead])
        if day in [moment(b["start"]).astimezone(self.tz).date() for b in ahead]:
            return self._refuse("They already have a booking that day. Offer to move it instead.")
        if self.per_day():
            return self.place(day, exclude) or self._refuse("No room that day.", alternatives=self.alternatives(day, exclude))
        # A moved booking keeps the length the owner gave it.
        begin, length = self.when(start), self.minutes(moving) if moving and moving["mode"] == "times" else self.settings["duration"]
        problem = self._why_not(begin, self.times(day, exclude, length), length)
        if problem:
            return self._refuse(f"That time is {problem}.", alternatives=self.alternatives(begin, exclude, length))
        return begin, self.later(begin, length)

    def _late(self, booking):
        """Too near to change freely. A time the business chose at short notice never is."""
        return not booking.get("loose") and moment(booking["start"]) - self.now() < timedelta(hours=self.settings["cancel-hours"])

    def _moved(self, booking, begin, end, mode):
        """The booking at a time the owner chose."""
        same_time = moment(booking["start"]) == begin
        short = begin - self.now() < timedelta(hours=self.settings["cancel-hours"] + 24)
        after = {k: v for k, v in booking.items() if k != "loose"} | {"start": begin.isoformat(), "end": end.isoformat(), "mode": mode, "status": "confirmed"}
        return after | ({"loose": True} if (booking.get("loose") if same_time else short) else {})

    @locked
    def propose(self, customer, action, start=None, booking_id=None, reason=""):
        """Check a change and hold it until the customer says yes."""
        if action in ("book", "move") and not self._lookup_allowed(customer):
            return self._refuse("They have checked many times today. Ask them to try again tomorrow or contact the business.")
        booking = self._mine(customer, booking_id) if action != "book" else None
        if action == "book" and not self.people.get(customer).get("name"):
            return self._refuse("Ask for their name and save it with set_my_name first.", **self.my_name(customer))
        reason = self._words(reason, 120)
        checked = self._check(customer, action, start, booking)
        if isinstance(checked, dict):
            return checked
        proposals = {k: p for k, p in files.read(self.file("proposals.json"), {}).items() if p["until"] > self.now().timestamp()}
        proposal = "p" + secrets.token_hex(8)
        proposals[proposal] = {"customer": customer, "action": action, "start": start, "booking_id": booking_id, "reason": reason,
                               "was": booking["start"] if booking else None,
                               "until": self.now().timestamp() + PROPOSAL_MINUTES * 60}
        files.write(self.file("proposals.json"), proposals)
        details = {"action": action}
        if booking:
            details["current"] = self.say(booking)
        if start:
            details["new"] = self.say({"start": checked[0].isoformat(), "mode": self.settings["mode"]})
        if action == "cancel" and self._late(booking):
            details["warning"] = "Cancelling this late counts like a missed booking. Tell them before they say yes."
        if action == "book" and self.settings["ask-reason"] == "yes" and not reason:
            details["reason"] = "None passed. If they said what it's for, prepare it again with reason before you confirm."
        return {"done": False, "needs_their_yes_to": details, "proposal_id": proposal,
                "next": "If you asked them about exactly this and they answered yes, call confirm now, without asking again. Asking for it is not that yes: then ask once, and wait for their answer."}

    def _check(self, customer, action, start, booking):
        if booking:
            if booking["status"] != "confirmed":
                return self._refuse("That booking is already cancelled or finished.")
            if self.started(booking):
                return self._refuse("That booking has already started, so it can't be changed.")
            if action == "move" and self._late(booking):
                return self._refuse(f"It's within {self.settings['cancel-hours']} hours of the start, too late to move. They can keep it or cancel.")
        return None if action == "cancel" else self._customer_target(customer, start, booking)

    @locked
    def confirm(self, customer, proposal_id):
        """Save a proposal the customer agreed to. Repeating it changes nothing."""
        booking_id = "b" + str(proposal_id)[1:]
        proposals = files.read(self.file("proposals.json"), {})
        proposal = proposals.get(proposal_id)
        if not proposal or proposal["customer"] != customer or proposal["until"] <= self.now().timestamp():
            return self._refuse("That offer has expired. Check the time again and ask once more.")
        if proposal.get("done"):
            return {"done": True, "booking": self.for_customer(self._mine(customer, proposal["done"]))}
        action, booking = proposal["action"], None
        if action == "book":
            existing = self.store.get(booking_id)
            if existing:
                return {"done": True, "booking": self.for_customer(existing)}
        else:
            booking = self._mine(customer, proposal["booking_id"])
            if booking["start"] != proposal["was"]:
                return self._refuse("The booking changed in the meantime.", booking=self.for_customer(booking))
        target = self._check(customer, action, proposal["start"], booking)
        if isinstance(target, dict):
            return target
        record = self.people.get(customer)
        if action == "book":
            changed = {"id": booking_id, "kind": "booking", "status": "confirmed", "mode": self.settings["mode"],
                       "customer": customer, "name": record["name"], "phone": record.get("phone", ""), "title": proposal["reason"], "note": "",
                       "by": "customer", "start": target[0].isoformat(), "end": target[1].isoformat()}
        elif action == "move":
            changed = {k: v for k, v in booking.items() if k != "loose"} | {"start": target[0].isoformat(), "end": target[1].isoformat(), "mode": self.settings["mode"]}
        else:
            changed = booking | {"status": "cancelled"} | ({"late": True} if self._late(booking) else {})
        if action == "book":
            # First, so a booking whose answer got lost is still theirs to hear about.
            self.set_known({changed["id"]: self.state(changed)})
        saved = self._save(changed, new=action == "book")
        self.set_known({changed["id"]: self.state(changed)})
        proposals[proposal_id]["done"] = changed["id"]
        files.write(self.file("proposals.json"), proposals)
        return {"done": True, "booking": self.for_customer(saved)}

    # --- the owner

    def for_owner(self, booking):
        start, end = (moment(booking[k]).astimezone(self.tz) for k in ("start", "end"))
        if booking["kind"] != "booking":
            return {"booking_id": booking["id"], "kind": "blocked" if booking["kind"] == "block" else "other calendar event",
                    "start": start.isoformat(), "end": end.isoformat(), "title": booking.get("title", "")}
        shown = {"booking_id": booking["id"], "name": booking.get("name", ""), "phone": booking.get("phone", ""),
                 "when": self.say(booking), "start": start.isoformat(), "end": end.isoformat(), "status": booking["status"]}
        return shown | {k: booking[k] for k in ("title", "note", "late") if booking.get(k)} | (
            {"day_only": True} if booking["mode"] == "per-day" else {}) | (
            {"not_told_yet": True} if self.news(booking) else {})

    def _get(self, booking_id, kind="booking"):
        booking = self.store.get(str(booking_id))
        if not booking or booking["kind"] != kind:
            raise Denied("There's no such booking. List the bookings again.")
        return booking

    def _journal(self, label, pairs, changes=None):
        """pairs: each booking as it was, or None when it is new, and as it will be."""
        steps = files.read(self.file("undo.json"), [])
        steps.append({"label": label, "before": {after["id"]: before for before, after in pairs},
                      "after": {after["id"]: mark(after) for _, after in pairs}, "settings": changes})
        files.write(self.file("undo.json"), steps[-UNDO_STEPS:])

    def _telling(self, bookings):
        known = self.known()
        waiting = [b for b in bookings if self.news(b, known)]
        reach = {b["customer"]: bool(self.people.get(self.people.current(b["customer"])).get("ref")) for b in waiting}
        return {"being_told": sorted({b["name"] for b in waiting if reach[b["customer"]]}),
                "cannot_be_told": sorted({b["name"] for b in waiting if not reach[b["customer"]]})}

    def _apply(self, label, pairs):
        """Save owner changes one by one, with undo. pairs: (before or None, after)."""
        done, failed = [], []
        self._journal(label, pairs)
        for number, (before, after) in enumerate(pairs):
            try:
                done.append(self._save(after, new=before is None))
            except Conflict as problem:
                failed.append({"name": after["name"] or after["title"], "reason": str(problem)})
            except Unavailable as problem:
                if not done:
                    raise
                failed += [{"name": a["name"], "reason": str(problem)} for _, a in pairs[number:]]
                break
        result = {"done": not failed, "bookings": [self.for_owner(b) for b in done]} | self._telling(done)
        if failed and done:
            result["reason"] = "Only some of it was saved: `bookings` were, `failed` were not."
        elif failed:
            result["reason"] = "Nothing was saved."
        return result | ({"failed": failed} if failed else {})

    @locked
    def bookings(self, first=None, last=None, query=None, cancelled=False):
        start = self.day(first) if first else self.now().date()
        end = self.day(last) if last else (start if first else start + timedelta(days=30 if query else 7))
        if end < start or (end - start).days > 366:
            raise Invalid("Give a first and last day up to a year apart.")
        found = self.store.between(datetime.combine(start, time(), self.tz), datetime.combine(end + timedelta(days=1), time(), self.tz), cancelled)
        if query:
            ids = {i for p in self.people.find(query) for i in self.people.ids(p["customer_id"])}
            words = str(query).lower()
            found = [b for b in found if b.get("customer") in ids or words in f"{b.get('name', '')} {b.get('title', '')} {b.get('note', '')}".lower()]
        return {"from": start.isoformat(), "to": end.isoformat(), "bookings": [self.for_owner(b) for b in found if b["kind"] == "booking" or b["status"] != "cancelled"]}

    @locked
    def find_customers(self, query):
        return {"customers": self.people.find(query)}

    @locked
    def day_overview(self, day):
        day = self.day(day)
        result = {"day": f"{day:%A} {day.isoformat()}", "open": not self.closed(day)}
        if self.per_day():
            return result | {"booked": len(self.day_bookings(day)), "limit": self.settings["per-day"]}
        return result | {"free_times": [t.isoformat() for t in self.times(day)]}

    def _owner_target(self, start, minutes, booking=None, overlap=False, taken=()):
        """(start, end, mode) for an owner change. Only another booking stops it."""
        exclude = booking["id"] if booking else None
        if len(str(start)) <= 10 and (self.per_day() or (booking and booking["mode"] == "per-day")):
            day = self.day(start)
            if day < self.now().date():
                raise Invalid("That day has passed.")
            place = self.place(day, exclude, past_limit=True) or (self.hours(day)[0], self.later(self.hours(day)[0], PLACE_MINUTES))
            return *place, "per-day"
        begin = self.when(start)
        if begin < self.now():
            raise Invalid("That time has passed.")
        length = minutes or (booking and booking["mode"] == "times"
                             and self.minutes(booking)) or self.settings["duration"]
        end = self.later(begin, int(length))
        if not overlap and (self.clashes(begin, end, exclude) or any(a < end and b > begin for a, b in taken)):
            raise Conflict(f"{self.say({'start': begin.isoformat(), 'mode': 'times'})} is already taken.")
        return begin, end, "times"

    def _minutes(self, minutes):
        if minutes is not None and (type(minutes) is not int or not 5 <= minutes <= 1440):
            raise Invalid("A booking can be 5 to 1440 minutes long.")
        return minutes

    @locked
    def create(self, name, start, phone=None, customer_id=None, minutes=None, title="", note="", overlap=False):
        try:
            begin, end, mode = self._owner_target(start, self._minutes(minutes), overlap=overlap)
        except Conflict as problem:
            wanted = self.when(start)
            closest = sorted(self.times(wanted.date()), key=lambda t: abs(t - wanted))[:6]
            return self._refuse(str(problem), free_times=[t.isoformat() for t in sorted(closest)])
        if customer_id:
            customer = self.people.current(customer_id)
            if not self.people.get(customer):
                raise Denied("There's no such customer. Search for them again.")
        else:
            customer = self.people.for_owner(name, phone)
        record = self.people.get(customer)
        booking = {"id": "b" + secrets.token_hex(8), "kind": "booking", "status": "confirmed", "mode": mode, "customer": customer,
                   "name": clean_name(name or record.get("name") or record.get("short_name", "")), "phone": record.get("phone", ""),
                   "title": self._words(title, 120), "note": self._words(note, 500), "by": "owner",
                   "start": begin.isoformat(), "end": end.isoformat()}
        others = [self.say(b) for c in self.people.ids(customer) for b in self.store.of_customer(c) if b["kind"] == "booking" and b["status"] == "confirmed" and not self.started(b)]
        result = self._apply(f"booking {booking['name']}", [(None, booking)])
        if others:
            result["they_also_have"] = others
        if not self.open_at(begin, end) and mode == "times":
            result["note"] = "This is outside the opening hours."
        return result

    @staticmethod
    def _words(text, limit):
        text = "".join(c for c in " ".join(str(text or "").split()) if c.isprintable())
        if len(text) > limit:
            raise Invalid(f"Keep that under {limit} characters.")
        return text

    @locked
    def move(self, moves, overlap=False):
        """moves: [{booking_id, start, minutes?}]. All of them, or none."""
        if not isinstance(moves, list) or not 1 <= len(moves) <= 200 or len({m.get("booking_id") for m in moves}) != len(moves):
            raise Invalid("Give each booking to move once.")
        bookings = [self._get(m.get("booking_id")) for m in moves]
        if any(b["status"] == "cancelled" for b in bookings):
            return self._refuse("A cancelled booking has to be restored first.")
        leaving = {b["id"] for b in bookings}
        pairs, taken, problems = [], [], []
        for item, booking in zip(moves, bookings):
            try:
                # Bookings that are moving away don't block each other.
                begin, end, mode = self._owner_target(item.get("start"), self._minutes(item.get("minutes")), booking, True, taken)
                if mode == "times" and not overlap and (any(a < end and b > begin for a, b in taken) or any(
                        other["id"] not in leaving for other in self._overlapping(begin, end))):
                    raise Conflict(f"{self.say({'start': begin.isoformat(), 'mode': 'times'})} is already taken.")
                if mode == "per-day":
                    begin, end = self._after(begin, end, taken)
                taken.append((begin, end))
                pairs.append((booking, self._moved(booking, begin, end, mode)))
            except Conflict as problem:
                problems.append({"name": booking["name"], "reason": str(problem)})
        if problems:
            return self._refuse("Nothing was moved.", problems=problems)
        return self._apply(f"moving {len(pairs)} booking(s)", pairs)

    def _after(self, begin, end, taken):
        while any(a < end and b > begin for a, b in taken):
            begin, end = end, self.later(end, PLACE_MINUTES)
        return begin, end

    def _overlapping(self, start, end):
        """Bookings, blocks and other busy time over a period, each with an ID."""
        inside = [b for b in self.store.between(start, end) if moment(b["start"]) < end and moment(b["end"]) > start]
        spans, found = {(moment(b["start"]), moment(b["end"])) for b in inside}, [b for b in inside if not b.get("free")]
        return found + [{"id": None} for a, b in self.store.busy(start, end) if a < end and b > start and (a, b) not in spans]

    @locked
    def move_day(self, from_day, to_day):
        """Move a whole day: each booking keeps its time when that is free, and
        otherwise takes the next free time."""
        source, target = self.day(from_day), self.day(to_day)
        bookings = [b for b in self.day_bookings(source) if b["status"] == "confirmed"]
        if source == target or not bookings:
            return self._refuse("There's nothing to move.")
        moves, taken = [], []
        for booking in bookings:
            if booking["mode"] == "per-day":
                moves.append({"booking_id": booking["id"], "start": target.isoformat()})
                continue
            minutes = self.minutes(booking)
            wanted = self.at(target, moment(booking["start"]).astimezone(self.tz).strftime("%H:%M"))
            free = sorted({wanted, *self.times(target)}, key=lambda t: (t < wanted, t))
            for begin in free:
                end = self.later(begin, minutes)
                if begin > self.now() and self.open_at(begin, end) and not self.clashes(begin, end) and not any(a < end and b > begin for a, b in taken):
                    taken.append((begin, end))
                    moves.append({"booking_id": booking["id"], "start": begin.isoformat()})
                    break
            else:
                return self._refuse(f"{target:%A} doesn't have room for all {len(bookings)} bookings, so nothing was moved.",
                                    free_times=[t.isoformat() for t in self.times(target)], to_move=[self.for_owner(b) for b in bookings])
        return self.move(moves)

    def _next_free(self, booking, avoid, planned, stay):
        """The first free time after a booking's own, on a day its customer has nothing
        else. planned: (customer, day) of the others being moved. stay: a booking for
        a day may keep its day."""
        customer = self.people.current(booking["customer"])
        begin = max(moment(booking["start"]).astimezone(self.tz), self.now())
        elsewhere = {moment(b["start"]).astimezone(self.tz).date() for c in self.people.ids(customer) for b in self.store.of_customer(c)
                     if b["kind"] == "booking" and b["status"] == "confirmed" and b["id"] != booking["id"]} | {d for c, d in planned if c == customer}
        reopens = max([begin, *(end for _, end in avoid)]).date()  # after a long closure
        for day in (begin.date() + timedelta(days=n) for n in range((reopens - begin.date()).days + self.settings["days-ahead"] + 1)):
            opening, closing = self.hours(day)
            if day in elsewhere or any(a <= opening and b >= closing for a, b in avoid):
                continue
            if booking["mode"] == "per-day":
                own = day == moment(booking["start"]).astimezone(self.tz).date()
                if own and not stay:
                    continue
                if found := self.place(day, booking["id"], avoid=avoid, joining=0 if own else sum(d == day for _, d in planned)):
                    return found
                continue
            for start in self.times(day, booking["id"], self.minutes(booking), avoid):
                if start > begin:
                    return start, self.later(start, self.minutes(booking))
        return None

    def _reschedule(self, bookings, avoid=(), stay=True):
        """(pairs to save, bookings with nowhere to go), earliest first."""
        pairs, stuck, avoid, planned = [], [], list(avoid), []
        real, self.store = self.store, Snapshot(self.store, datetime.combine(self.now().date(), time(), self.tz))
        try:
            for booking in sorted(bookings, key=lambda b: moment(b["start"])):
                found = self._next_free(booking, avoid, planned, stay)
                if not found:
                    stuck.append(booking)
                    continue
                pairs.append((booking, self._moved(booking, *found, booking["mode"])))
                planned.append((self.people.current(booking["customer"]), found[0].date()))
                if booking["mode"] == "times":
                    avoid.append(found)
        finally:
            self.store = real
        return pairs, stuck

    @locked
    def move_to_next_free(self, booking_ids):
        """Give each booking the next free time after its own."""
        if not isinstance(booking_ids, list) or not booking_ids:
            raise Invalid("Say which bookings to move.")
        bookings = [self._get(i) for i in dict.fromkeys(booking_ids)]
        if any(b["status"] != "confirmed" or self.started(b) for b in bookings):
            return self._refuse("Only upcoming bookings can be moved.")
        # None of them may land on a time that is being given up.
        leaving = [(moment(b["start"]), moment(b["end"])) for b in bookings if b["mode"] == "times"]
        pairs, stuck = self._reschedule(bookings, leaving, stay=False)
        if stuck:
            return self._refuse("Nothing was moved: there's no free time for everyone.", no_room_for=[self.for_owner(b) for b in stuck])
        return self._apply(f"moving {len(pairs)} booking(s)", pairs)

    @locked
    def edit(self, booking_id, name=None, phone=None, title=None, note=None, minutes=None):
        booking = self._get(booking_id)
        after = dict(booking)
        # Everything that can be refused comes before anything is changed.
        if name is not None:
            after["name"] = clean_name(name)
        if title is not None:
            after["title"] = self._words(title, 120)
        if note is not None:
            after["note"] = self._words(note, 500)
        if self._minutes(minutes):
            begin = moment(booking["start"]).astimezone(self.tz)
            after["end"] = self.later(begin, minutes).isoformat()
            if booking["mode"] == "times" and self.clashes(begin, moment(after["end"]), booking["id"]):
                return self._refuse("That would run into another booking.")
        before = customer = self.people.current(booking["customer"])
        if phone is not None:
            customer = self.people.set_phone(customer, phone)
            after |= {"customer": customer, "phone": self.people.get(customer)["phone"]}
        if name is not None:
            self.people.set_name(customer, name)
        if customer == before:
            if after == booking:
                raise Invalid("Say what to change.")
            return self._apply(f"changing {booking['name']}'s booking", [(booking, after)])
        # Someone else's now: one person loses a booking and another gets one,
        # so each hears their own news, also if it is undone.
        if name is None and self.people.get(customer).get("name"):
            after["name"] = self.people.get(customer)["name"]
        if self.people.get(before).get("ref"):
            # What it was about is the first person's business only.
            after |= {"title": after["title"] if title is not None else "", "note": after["note"] if note is not None else ""}
        gone = booking | {"status": "cancelled"}
        result = self._apply(f"giving {booking['name']}'s booking to {after['name']}", [(booking, gone), (None, after | {"id": "b" + secrets.token_hex(8), "by": "owner"})])
        if not self.people.get(before).get("ref"):
            self.set_known({booking["id"]: self.state(gone)})  # nobody to tell: only a number was corrected
            result |= self._telling([b for b in self.store.of_customer(customer) if b["kind"] == "booking"])
        return result

    @locked
    def cancel(self, booking_ids):
        if not isinstance(booking_ids, list) or not booking_ids:
            raise Invalid("Say which bookings to cancel.")
        bookings = [self._get(i) for i in dict.fromkeys(booking_ids)]
        return self._apply(f"cancelling {len(bookings)} booking(s)",
                           [(b, b | {"status": "cancelled"}) for b in bookings if b["status"] != "cancelled"])

    @locked
    def restore(self, booking_id, overlap=False):
        booking = self._get(booking_id)
        if booking["status"] != "cancelled":
            return self._refuse("That booking isn't cancelled.")
        if not overlap and booking["mode"] == "times" and self.clashes(moment(booking["start"]), moment(booking["end"]), booking["id"]):
            return self._refuse("That time has been taken since.")
        return self._apply(f"restoring {booking['name']}'s booking",
                           [(booking, {k: v for k, v in booking.items() if k != "late"} | {"status": "confirmed"})])

    @locked
    def missed(self, booking_id, missed=True):
        """Mark that someone didn't come, or clear it (also a late cancellation)."""
        booking = self._get(booking_id)
        if booking["status"] == "cancelled":
            if missed:
                return self._refuse("That booking was cancelled.")
            after = {k: v for k, v in booking.items() if k != "late"} | {"late": False}
        elif moment(booking["start"]) > self.now():
            return self._refuse("That booking hasn't started yet.")
        else:
            after = booking | {"status": "missed" if missed else "confirmed"}
        return self._apply(f"marking {booking['name']}'s booking", [(booking, after)])

    @locked
    def block(self, start, end, title="", bookings="reschedule"):
        """Close a period. Bookings in it move to the next free time, unless
        asked to keep or cancel them."""
        if bookings not in ("reschedule", "keep", "cancel"):
            raise Invalid("Bookings can be reschedule, keep or cancel.")
        begin = self.hours_start(start)
        finish = self.hours_start(end, last=True)
        if finish <= begin or finish - begin > timedelta(days=366) or finish < self.now():
            raise Invalid("Give a start and a later end.")
        block = {"id": "k" + secrets.token_hex(8), "kind": "block", "status": "confirmed", "mode": "times", "customer": "", "name": "",
                 "phone": "", "title": self._words(title, 120), "note": "", "by": "owner", "start": begin.isoformat(), "end": finish.isoformat()}
        around = self.store.between(datetime.combine(begin.date(), time(), self.tz), datetime.combine(finish.date() + timedelta(days=1), time(), self.tz))
        affected = [b for b in around if (self._day_gone(b, begin, finish) or moment(b["start"]) < finish and moment(b["end"]) > begin) and b["kind"] == "booking" and b["status"] == "confirmed" and not self.started(b)]
        pairs, staying = [], affected
        if bookings == "reschedule":
            pairs, staying = self._reschedule(affected, [(begin, finish)])
        elif bookings == "cancel":
            pairs, staying = [(b, b | {"status": "cancelled"}) for b in affected], []
        result = self._apply("closing time", [(None, block), *pairs])
        changed = [b for b in result.pop("bookings") if b.get("kind") != "blocked"]
        reached = {b["booking_id"] for b in changed}
        staying = [*staying, *(b for b, _ in pairs if b["id"] not in reached)]
        return result | {"blocked": self.for_owner(block), "cancelled" if bookings == "cancel" else "rescheduled": changed,
                         "bookings_still_in_it": [self.for_owner(b) for b in staying]}

    def _day_gone(self, booking, begin, finish):
        """Whether closing this period leaves a booking for a day no open time that day."""
        if booking["mode"] != "per-day" or booking["kind"] != "booking":
            return False
        day = moment(booking["start"]).astimezone(self.tz).date()
        opening, closing = self.hours(day)
        closures = [(moment(b["start"]), moment(b["end"])) for b in self.store.between(opening, closing) if b["kind"] != "booking"]
        return not self._works(day, [*closures, (begin, finish)])

    def hours_start(self, text, last=False):
        """A time, or a whole day when only the date is given."""
        if len(str(text)) > 10:
            return self.when(text)
        return datetime.combine(self.day(text) + timedelta(days=1 if last else 0), time(), self.tz)

    @locked
    def unblock(self, block_id):
        block = self._get(block_id, "block")
        after = block | {"status": "cancelled"}
        self._journal("unblocking time", [(block, after)])
        self._save(after)
        return {"done": True}

    def outside_hours(self, values):
        """Upcoming bookings that no longer fit these settings' days and hours."""
        now, self_settings, tz = self.now(), self.settings, self.tz
        upcoming = [b for b in self.store.between(now, now + AHEAD) if b["kind"] == "booking" and b["status"] == "confirmed"]
        try:
            fits_now = {b["id"] for b in upcoming if self.open_at(moment(b["start"]).astimezone(self.tz), moment(b["end"]).astimezone(self.tz))}
            self.settings, self.tz = values, ZoneInfo(values["timezone"])
            return [self.for_owner(b) for b in upcoming if b["id"] in fits_now
                    and not self.open_at(moment(b["start"]).astimezone(self.tz), moment(b["end"]).astimezone(self.tz))]
        finally:
            self.settings, self.tz = self_settings, tz

    @locked
    def change_settings(self, changes, ask_first=False):
        """Existing bookings never move by themselves: those that no longer fit
        are listed, and with ask_first nothing is saved until asked again."""
        values = settings.merge(self.settings, changes)
        affected = self.outside_hours(values) if {"days", "hours", "breaks", "timezone"} & set(changes) else []
        if affected and ask_first:
            return self._refuse("Some bookings would be outside the new hours.", bookings_outside_hours=affected)
        self._journal("changing settings", [], {k: self.settings[k] for k in changes})
        settings.save(values)
        self.settings, self.tz = values, ZoneInfo(values["timezone"])
        return {"done": True, "settings": {k: settings.show(k, values[k]) for k in changes}} | (
            {"bookings_outside_hours": affected} if affected else {})

    @locked
    def undo(self):
        steps = files.read(self.file("undo.json"), [])
        if not steps:
            return self._refuse("There's nothing to undo.")
        step, restored, clash, changed = steps[-1], [], [], []
        for booking_id, before in step["before"].items():
            now = self.store.get(booking_id)
            if now is None or (before and mark(now) != step["after"][booking_id] and mark(now) == mark(before)):
                continue  # it was never saved, or is already back
            if mark(now) != step["after"][booking_id]:
                if before or now["status"] != "cancelled":
                    changed.append(now["name"] or now["title"])
                continue
            after = (before | ({"etag": now["etag"]} if "etag" in now else {})) if before else now | {"status": "cancelled"}
            if after["kind"] == "booking" and after["status"] == "confirmed" and self.started(after) and moment(after["start"]) != moment(now["start"]):
                changed.append(after["name"])  # that time has passed
            else:
                restored.append(after)
        back = {b["id"] for b in restored}
        for after in restored:
            start, end = moment(after["start"]), moment(after["end"])
            if after["status"] == "confirmed" and after["mode"] == "times" and self.clashes(start, end, after["id"]) and any(
                    o["id"] not in back for o in self._overlapping(start, end)):
                clash.append(self.for_owner(after)["when"] if after["kind"] == "booking" else "the closed time")
        if clash:
            return self._refuse(f"Something else is booked there now: {', '.join(clash)}. Nothing was undone.")
        if changed and not restored and not step["settings"]:
            files.write(self.file("undo.json"), steps[:-1])
            return self._refuse(f"It can't be undone, because it was changed again since, or its time has passed: {', '.join(changed)}. Read the bookings again.")
        done = [self._save(b) for b in restored]
        if step["settings"]:
            settings.save(self.settings | step["settings"])
        files.write(self.file("undo.json"), steps[:-1])
        return {"done": True, "undid": step["label"], "bookings": [self.for_owner(b) for b in done if b["kind"] == "booking"]} | self._telling(done) | (
            {"left_as_they_are": changed, "why": "These were changed again since, or their old time has passed."} if changed else {})
