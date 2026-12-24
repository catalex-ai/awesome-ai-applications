"""What each agent can call. The customer list and the owner list never mix."""
import json

from . import files, settings
from .desk import Denied, Desk
from .settings import Invalid
from .store import Conflict, Unavailable

TEXT, WHOLE, YES_NO = {"type": "string"}, {"type": "integer"}, {"type": "boolean"}
START = {"type": "string", "description": "YYYY-MM-DDTHH:MM in the business's time, or only YYYY-MM-DD when bookings are for a day"}
DAY = {"type": "string", "description": "YYYY-MM-DD"}


def tool(description, required=(), **properties):
    return {"description": description, "inputSchema": {"type": "object", "properties": properties,
                                                        "required": list(required), "additionalProperties": False}}


CUSTOMER = {
    "get_business_info": tool("The business: name, hours, address, services, prices, policies, common questions, today's date, and the words and tone to use. Call it first in every conversation."),
    "my_bookings": tool("This person's own bookings, read fresh."),
    "free_times": tool("Free times. Without a day, the next few. With `near`, the free times closest to the one they want.", day=DAY, near=START),
    "get_my_name": tool("The name saved for this person, or a suggested one to check with them."),
    "set_my_name": tool("Save the name this person gave.", ["name"], name=TEXT),
    "prepare_booking": tool("Check and hold a new booking. Nothing is booked until confirm. If you asked about exactly this and they said yes, call confirm next.", ["start"], start=START, reason={"type": "string", "description": "What it's for, in their words, if they said"}),
    "prepare_move": tool("Check and hold a move of one of their bookings. Nothing changes until confirm.", ["booking_id", "start"], booking_id=TEXT, start=START),
    "prepare_cancel": tool("Check and hold a cancellation. Nothing changes until confirm.", ["booking_id"], booking_id=TEXT),
    "confirm": tool("Save a prepared change, only after this person said yes to it.", ["proposal_id"], proposal_id=TEXT),
}

OWNER = {
    "show_bookings": tool("Bookings, blocked time and calendar events from today, or between two days. `query` finds a name, phone, title or note.", first_day=DAY, last_day=DAY, query=TEXT, include_cancelled=YES_NO),
    "show_day": tool("Whether a day is open, and its free times or places.", ["day"], day=DAY),
    "find_customers": tool("Customers by part of a name or phone number.", ["query"], query=TEXT),
    "create_booking": tool("Book for anyone, at once. Give the phone number whenever you know it: it links the booking to that person.", ["name", "start"], name=TEXT, start=START, phone=TEXT,
                           customer_id={"type": "string", "description": "From find_customers, for someone already known"}, minutes=WHOLE, title=TEXT, note=TEXT,
                           allow_overlap={"type": "boolean", "description": "Only when the owner said to book over what is there"}),
    "move_bookings": tool("Move one or many bookings to exact times, at once. All move, or none.", ["moves"], allow_overlap=YES_NO,
                          moves={"type": "array", "items": {"type": "object", "properties": {"booking_id": TEXT, "start": START, "minutes": WHOLE}, "required": ["booking_id", "start"], "additionalProperties": False}}),
    "move_day": tool("Move every booking on one day to another day, keeping times where they are free.", ["from_day", "to_day"], from_day=DAY, to_day=DAY),
    "edit_booking": tool("Change a booking's name, phone, title, note or length.", ["booking_id"], booking_id=TEXT, name=TEXT, phone=TEXT, title=TEXT, note=TEXT, minutes=WHOLE),
    "cancel_bookings": tool("Cancel one or many bookings, at once.", ["booking_ids"], booking_ids={"type": "array", "items": TEXT}),
    "restore_booking": tool("Bring back a cancelled booking.", ["booking_id"], booking_id=TEXT, allow_overlap=YES_NO),
    "mark_missed": tool("Mark that someone didn't come. missed=false clears it, or excuses a late cancellation.", ["booking_id"], booking_id=TEXT, missed=YES_NO),
    "move_to_next_free": tool("Move bookings to the next free time after their own, for when the owner doesn't say where to.", ["booking_ids"], booking_ids={"type": "array", "items": TEXT}),
    "block_time": tool("Close a period or whole days, for when the owner can't work then. Upcoming bookings in it move to their next free time by themselves, and customers are told.", ["start", "end"], start=START, end=START, title=TEXT,
                       bookings={"type": "string", "description": "reschedule (the default), keep, or cancel: only when the owner said to leave or cancel them"}),
    "unblock_time": tool("Open blocked time again.", ["block_id"], block_id=TEXT),
    "get_settings": tool("Every setting and its value."),
    "change_settings": tool("Change settings, as text: for example {\"hours\": \"10:00-18:00\", \"duration\": \"45\"}. Names come from get_settings.", ["changes"], changes={"type": "object", "additionalProperties": TEXT}),
    "undo_last_change": tool("Take back the owner's last change, including a change to many bookings."),
    "who_was_told": tool("Whether customers have been messaged about recent changes."),
}


def _customer(desk, customer, name, a):
    if name == "get_business_info":
        with desk.open():
            return settings.public(desk.settings, desk.now().date())
    if name == "my_bookings":
        return {"bookings": desk.my_bookings(customer)}
    if name == "free_times":
        return desk.free_times(customer, a.get("day"), a.get("near"))
    if name == "get_my_name":
        return desk.my_name(customer)
    if name == "set_my_name":
        return desk.set_my_name(customer, a["name"])
    if name == "confirm":
        return desk.confirm(customer, a["proposal_id"])
    action = {"prepare_booking": "book", "prepare_move": "move", "prepare_cancel": "cancel"}[name]
    return desk.propose(customer, action, a.get("start"), a.get("booking_id"), a.get("reason", ""))


def _owner(desk, name, a):
    overlap = a.pop("allow_overlap", False)
    if name == "show_bookings":
        return desk.bookings(a.get("first_day"), a.get("last_day"), a.get("query"), a.get("include_cancelled", False))
    if name == "show_day":
        return desk.day_overview(a["day"])
    if name == "find_customers":
        return desk.find_customers(a["query"])
    if name == "create_booking":
        return desk.create(overlap=overlap, **a)
    if name == "move_bookings":
        return desk.move(a["moves"], overlap)
    if name == "move_day":
        return desk.move_day(a["from_day"], a["to_day"])
    if name == "edit_booking":
        return desk.edit(**a)
    if name == "cancel_bookings":
        return desk.cancel(a["booking_ids"])
    if name == "restore_booking":
        return desk.restore(a["booking_id"], overlap)
    if name == "mark_missed":
        return desk.missed(a["booking_id"], a.get("missed", True))
    if name == "block_time":
        return desk.block(a["start"], a["end"], a.get("title", ""), a.get("bookings", "reschedule"))
    if name == "move_to_next_free":
        return desk.move_to_next_free(a["booking_ids"])
    if name == "unblock_time":
        return desk.unblock(a["block_id"])
    if name == "get_settings":
        with desk.open():
            return {"today": f"{desk.now():%A %Y-%m-%d %H:%M}", "settings": {k: {"value": settings.show(k, desk.settings[k]), "means": spec[0]} for k, spec in settings.SPEC.items()}}
    if name == "change_settings":
        return desk.change_settings(a["changes"])
    if name == "undo_last_change":
        return desk.undo()
    from .notify import recent
    return {"messages": recent()}


KINDS = {"string": str, "integer": int, "boolean": bool, "array": list, "object": dict}


def check(schema, arguments):
    if not isinstance(arguments, dict):
        raise Invalid("Arguments must be an object.")
    properties = schema["properties"]
    unknown, missing = set(arguments) - set(properties), set(schema["required"]) - set(arguments)
    if unknown or missing:
        raise Invalid("; ".join([f"missing: {', '.join(sorted(missing))}"] * bool(missing) + [f"unknown: {', '.join(sorted(unknown))}"] * bool(unknown)))
    for key, value in arguments.items():
        kind = properties[key]["type"]
        if not isinstance(value, KINDS[kind]) or (kind == "integer" and isinstance(value, bool)) or len(str(value)) > 20000:
            raise Invalid(f"{key} must be a {kind}.")
        for item in value if kind == "array" else []:
            if properties[key]["items"]["type"] == "object":
                check(properties[key]["items"], item)
            elif not isinstance(item, str):
                raise Invalid(f"{key} must be a list of text.")


class Session:
    """One agent session. The role and person come from how CatalEx started the
    server, never from the model."""

    def __init__(self, role, person=None, details=None, desk=None, chat=True):
        if role not in ("owner", "customer"):
            raise ValueError("Unknown role")
        self.role, self.person, self.desk, self.chat = role, person, desk or Desk(), chat
        try:
            details = json.loads(details) if details else {}
        except ValueError:
            details = {}
        self.details = details if isinstance(details, dict) else {}
        self.tools = OWNER if role == "owner" else CUSTOMER

    def call(self, name, arguments):
        try:
            if name not in self.tools:
                raise Denied("That isn't something this assistant can do.")
            check(self.tools[name]["inputSchema"], arguments)
            return self._owner(name, dict(arguments)) if self.role == "owner" else self._customer(name, arguments)
        except (Invalid, Denied, Conflict) as problem:
            return {"done": False, "reason": str(problem)}
        except Unavailable as problem:
            return {"done": False, "appointment_book_unavailable": True, "reason": str(problem)}

    def _customer(self, name, arguments):
        if not self.person:
            raise Denied("I can't tell who is writing here, so I can't open any bookings. They should write in a direct chat.")
        with self.desk.open():
            customer = self.desk.people.identify(self.person, self.details)
        result = _customer(self.desk, customer, name, arguments)
        news = self.desk.tell_first(customer)
        return {"tell_customer_first": news} | result if news else result

    def _owner(self, name, arguments):
        result = _owner(self.desk, name, arguments)
        if name == "who_was_told":
            return result
        from .notify import service_running, unreported_failures
        failures = unreported_failures() if self.chat else []  # the website lists them itself
        if failures:
            result = {"could_not_tell": failures} | result
        if result.get("being_told") and not service_running():
            result["warning"] = "The Appointments service is off, so customers will only hear when they next write. Run: appointments start"
        return result
