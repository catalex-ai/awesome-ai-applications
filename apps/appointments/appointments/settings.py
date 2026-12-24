"""Every setting, with one parser for the CLI, the website, the owner agent and
the profile Claude writes at setup."""
import os
import re
from datetime import date, time
from zoneinfo import ZoneInfo

from . import files

DAYS = ("mon", "tue", "wed", "thu", "fri", "sat", "sun")


class Invalid(ValueError):
    """A value the person can fix; the message says how."""


def _text(limit, required=False):
    def parse(value):
        if not isinstance(value, str):
            raise Invalid("Use plain text.")
        value = "\n".join(" ".join(line.split()) for line in value.strip().splitlines())
        if required and not value:
            raise Invalid("This can't be empty.")
        if len(value) > limit:
            raise Invalid(f"Keep it under {limit} characters.")
        if any(not c.isprintable() and c != "\n" for c in value):
            raise Invalid("Use plain text.")
        return value
    return parse


UNITS = {" minutes": {"m": 1, "min": 1, "minute": 1, "h": 60, "hr": 60, "hour": 60}, " hours": {"h": 1, "hr": 1, "hour": 1, "day": 24}, " days": {"day": 1, "week": 7, "month": 30}}


def _number(low, high, unit=""):
    def parse(value):
        found = re.fullmatch(r"\s*(\d{1,4})\s*([a-z]*)\s*", str(value).lower())
        times = 1 if not found or not found[2] else UNITS.get(unit, {}).get(found[2].removesuffix("s"), 0)
        if not found or not times or not low <= int(found[1]) * times <= high:
            raise Invalid(f"Use a whole number from {low} to {high}{unit}.")
        return int(found[1]) * times
    return parse


def _clock(text):
    found = re.fullmatch(r"(\d{1,2})(?:[:.](\d{2}))?\s*(am|pm)?", text.strip().lower())
    if found:
        hour, minute, half = int(found[1]), int(found[2] or 0), found[3]
        if half and 1 <= hour <= 12:
            hour = hour % 12 + (12 if half == "pm" else 0)
        elif half:
            hour = 99
        if hour < 24 and minute < 60:
            return f"{hour:02d}:{minute:02d}"
    raise Invalid(f"“{text.strip()}” isn't a time. Use times like 9:00 or 5:30pm.")


def _span(value):
    parts = value if isinstance(value, list) else re.split(r"\s*(?:-|–|—|\bto\b)\s*", str(value).strip())
    if len(parts) != 2:
        raise Invalid("Use a start and an end, like 9:00-17:00.")
    start, end = _clock(parts[0]), _clock(parts[1])
    if start >= end:
        raise Invalid("The end must be after the start.")
    return [start, end]


def _spans(value):
    if value in ("", "none", None):
        return []
    items = value if isinstance(value, list) else [x for x in re.split(r"[,;\n]", str(value)) if x.strip()]
    spans = sorted(_span(x) for x in items)
    if len(spans) > 10 or any(a[1] > b[0] for a, b in zip(spans, spans[1:])):
        raise Invalid("Breaks can't overlap.")
    return spans


def _days(value):
    if isinstance(value, list) and value and all(type(x) is int and 0 <= x < 7 for x in value):
        return sorted(set(value))
    text = ",".join(value) if isinstance(value, list) and all(isinstance(x, str) for x in value) else str(value)
    text = re.sub(r"\s*(?:-|–|\bto\b)\s*", "-", text.lower().strip())
    if text in ("every day", "everyday", "daily", "all"):
        return list(range(7))
    chosen = set()
    for part in re.split(r"[,\s]+|\band\b", text):
        if not part:
            continue
        ends = [x[:3] for x in part.split("-")]
        if len(ends) > 2 or any(x not in DAYS for x in ends):
            raise Invalid("Use days like mon-fri or mon, wed, sat.")
        first, last = DAYS.index(ends[0]), DAYS.index(ends[-1])
        chosen |= {(first + i) % 7 for i in range((last - first) % 7 + 1)}
    if not chosen:
        raise Invalid("Choose at least one day.")
    return sorted(chosen)


def _timezone(value):
    try:
        return ZoneInfo(str(value).strip()).key
    except Exception:
        raise Invalid("Use a timezone like Asia/Kolkata or Europe/London.") from None


def _mode(value):
    words = {"times": "times", "time": "times", "slots": "times", "set times": "times",
             "per-day": "per-day", "per day": "per-day", "day": "per-day", "number per day": "per-day"}
    if str(value).strip().lower() not in words:
        raise Invalid("Use “times” for set times, or “per-day” for a number of bookings a day.")
    return words[str(value).strip().lower()]


def _yes_no(value):
    word = {"yes": "yes", "y": "yes", "on": "yes", "true": "yes", "no": "no", "n": "no", "off": "no", "false": "no"}.get(str(value).strip().lower())
    if not word:
        raise Invalid("Use yes or no.")
    return word


def _phone_or_empty(value):
    return phone(value) if str(value).strip() else ""


def phone(value):
    """A number with its country code, as +15550100200."""
    text = re.sub(r"[\s().\-‑–]", "", str(value))
    if text.startswith("00"):
        text = "+" + text[2:]
    if not re.fullmatch(r"\+[1-9]\d{6,14}", text):
        raise Invalid("Use the full number with its country code, like +91 98765 43210.")
    return text


def _rows(fields, most):
    """A list, one per line, columns split by |."""
    clean = _text(600)

    def parse(value):
        if isinstance(value, str):
            value = [dict(zip(fields, line.split("|"))) for line in value.splitlines() if line.strip()]
        if not isinstance(value, list) or len(value) > most:
            raise Invalid(f"Use up to {most} lines.")
        rows = []
        for row in value:
            row = {fields[0]: row} if isinstance(row, str) else row
            if not isinstance(row, dict) or set(row) - set(fields):
                raise Invalid(f"Use one per line: {' | '.join(fields)}.")
            row = {k: clean(str(v)) for k, v in row.items() if v is not None and str(v).strip()}
            if fields[0] not in row or (fields[-1] == "answer" and "answer" not in row):
                raise Invalid(f"Use one per line: {' | '.join(fields)}.")
            rows.append(row)
        return rows
    return parse


def _system_timezone():
    parts = os.path.realpath("/etc/localtime").split("zoneinfo/")
    try:
        return ZoneInfo(parts[-1]).key if len(parts) == 2 else "UTC"
    except Exception:
        return "UTC"


# key: (label, default, parser, group)
SPEC = {
    "name": ("Business name", "", _text(80, required=True), "Business"),
    "about": ("What you do", "", _text(600), "Business"),
    "address": ("Address", "", _text(300), "Business"),
    "phone": ("Phone customers can call", "", _phone_or_empty, "Business"),
    "days": ("Open days", [0, 1, 2, 3, 4], _days, "Hours"),
    "hours": ("Opening hours", ["09:00", "17:00"], _span, "Hours"),
    "breaks": ("Breaks", [], _spans, "Hours"),
    "timezone": ("Timezone", None, _timezone, "Hours"),
    "duration": ("Booking length (minutes)", 30, _number(5, 480, " minutes"), "Bookings"),
    "gap": ("Gap between bookings (minutes)", 0, _number(0, 240, " minutes"), "Bookings"),
    "mode": ("Set times, or a number per day", "times", _mode, "Bookings"),
    "per-day": ("Bookings a day, in per-day mode", 15, _number(1, 500), "Bookings"),
    "days-ahead": ("How many days ahead customers can book", 14, _number(1, 365, " days"), "Bookings"),
    "max-upcoming": ("Most upcoming bookings one customer can have", 1, _number(1, 50), "Bookings"),
    "cancel-hours": ("Hours before a booking when it's too late to move it", 12, _number(0, 168, " hours"), "Bookings"),
    "missed-limit": ("Missed bookings in 7 days before a customer must call", 2, _number(1, 50), "Bookings"),
    "reminder-hours": ("Hours before a booking to remind the customer (0 for never)", 24, _number(0, 168, " hours"), "Bookings"),
    "ask-reason": ("Ask what a booking is for (yes or no)", "no", _yes_no, "Bookings"),
    "booking-word": ("What you call a booking", "appointment", _text(30, required=True), "Wording"),
    "customer-word": ("What you call a customer", "customer", _text(30, required=True), "Wording"),
    "agent-name": ("The assistant's name", "", _text(60), "Wording"),
    "greeting": ("Greeting", "", _text(300), "Wording"),
    "tone": ("How the assistant sounds", "warm and brief", _text(200), "Wording"),
    "services": ("Services: name | price | note", [], _rows(("name", "price", "note"), 40), "Information"),
    "policies": ("Policies, one per line", [], _rows(("policy",), 20), "Information"),
    "faq": ("Common questions: question | answer", [], _rows(("question", "answer"), 40), "Information"),
}


def parse(key, value):
    if key not in SPEC:
        raise Invalid(f"There's no setting called “{key}”.")
    return SPEC[key][2](value)


def defaults():
    values = {key: spec[1] for key, spec in SPEC.items()}
    values["timezone"] = _system_timezone()
    return values


def check_together(values):
    """Rules that involve more than one setting."""
    opening, closing = (time.fromisoformat(x) for x in values["hours"])
    if any(not opening <= time.fromisoformat(a) or not time.fromisoformat(b) <= closing for a, b in values["breaks"]):
        raise Invalid("Breaks must be inside your opening hours.")
    if (closing.hour - opening.hour) * 60 + closing.minute - opening.minute < values["duration"]:
        raise Invalid("A booking is longer than your opening hours.")
    return values


def load():
    saved = files.read(files.data_dir() / "settings.json", {})
    return defaults() | {k: v for k, v in saved.items() if k in SPEC}


def merge(current, changes):
    """current with changes applied, every value checked."""
    if not isinstance(changes, dict) or not changes:
        raise Invalid("Say which setting to change.")
    parsed = {}
    for key, value in changes.items():
        try:
            parsed[key] = parse(key, value)
        except Invalid as problem:
            raise Invalid(f"{SPEC[key][0]}: {problem}" if key in SPEC else str(problem)) from None
    return check_together(current | parsed)


def save(values):
    files.write(files.data_dir() / "settings.json", values)


def show(key, value):
    """A value as the text its parser reads back."""
    if key == "days":
        runs, days = [], list(value)
        while days:
            run = [days.pop(0)]
            while days and days[0] == run[-1] + 1:
                run.append(days.pop(0))
            runs.append(DAYS[run[0]] if len(run) == 1 else f"{DAYS[run[0]]}-{DAYS[run[-1]]}")
        return ", ".join(runs)
    if key == "hours":
        return "-".join(value)
    if key == "breaks":
        return ", ".join("-".join(x) for x in value)
    if isinstance(value, list):
        fields = {"services": ("name", "price", "note"), "faq": ("question", "answer")}.get(key, ("policy",))
        return "\n".join(" | ".join(row.get(f, "") for f in fields).rstrip(" |") for row in value)
    return str(value)


def agent_name(values):
    return values["agent-name"] or f"{values['name'] or 'Booking'} assistant"


def public(values, today: date):
    """What a customer may be told."""
    shown = {key: show(key, values[key]) if key in ("days", "hours", "breaks") else values[key]
             for key in ("name", "about", "address", "phone", "days", "hours", "breaks", "timezone", "booking-word",
                         "greeting", "tone", "services", "policies", "faq", "days-ahead", "cancel-hours", "ask-reason")}
    shown = {k: v for k, v in shown.items() if v not in ("", [])}
    if values["mode"] == "times":
        shown["duration_minutes"] = values["duration"]
    return shown | {"assistant_name": agent_name(values), "bookings_are": "for a set time" if values["mode"] == "times"
                    else "for a day, with no set time", "today": f"{today:%A} {today.isoformat()}"}
