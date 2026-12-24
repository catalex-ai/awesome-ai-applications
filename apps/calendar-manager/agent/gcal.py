"""Events and time. Everything is compared in UTC and shown in a named time zone, so
daylight saving and all-day events come out right."""
from datetime import date, datetime, timedelta, timezone
from urllib.parse import quote

from kit import clock, google, store, web
from kit.mcp import Refused

UTC = timezone.utc
EVENTS = google.CALENDAR + "/calendars/primary/events"
MOST = 2500


def day(text):
    try:
        return date.fromisoformat(text)
    except ValueError:
        raise Refused("Use a date such as 2027-01-05.") from None


def wall(naive, tz):
    """A time on the clock in tz, as UTC. A time the clocks skip is refused."""
    found = naive.replace(tzinfo=tz).astimezone(UTC)
    if found.astimezone(tz).replace(tzinfo=None) != naive:
        raise Refused(f"{naive:%H:%M} doesn't exist on {naive:%Y-%m-%d}: the clocks go forward then. Pick another time.")
    return found


def twice(moment, tz):
    """True if the clocks go back and this time comes round twice."""
    here = moment.astimezone(tz)
    return here.replace(fold=0).utcoffset() != here.replace(fold=1).utcoffset()


def moment(text, tz):
    try:
        value = datetime.fromisoformat(text)
    except ValueError:
        raise Refused("Use a date and time such as 2027-01-05T09:30.") from None
    return value.astimezone(UTC) if value.tzinfo else wall(value, tz)


def midnight(on, tz):
    return datetime(on.year, on.month, on.day, tzinfo=tz).astimezone(UTC)


def calendar_zone():
    """The calendar's own time zone, as Google last told it."""
    return store.setting("calendar_zone") or clock.local_zone()


def read(raw, tz):
    """A Google event as the few things the tools need."""
    guests = raw.get("attendees") or []
    mine = next((g for g in guests if g.get("self")), {})
    all_day = bool(raw["start"].get("date"))
    start, end = ((midnight(day(raw[k]["date"]), tz) if all_day else datetime.fromisoformat(raw[k]["dateTime"].replace("Z", "+00:00")).astimezone(UTC)) for k in ("start", "end"))
    return {
        "id": raw["id"], "etag": raw.get("etag"), "title": raw.get("summary") or "(no title)", "place": raw.get("location") or "", "start": start, "end": end,
        "all_day": all_day, "first": raw["start"].get("date"), "after": raw["end"].get("date"), "zone": raw["start"].get("timeZone"),
        "guests": [g["email"] for g in guests if not g.get("self") and not g.get("resource") and g.get("email")], "organiser": raw.get("organizer") or {}, "series": raw.get("recurringEventId"),
        "busy": raw.get("transparency") != "transparent" and mine.get("responseStatus") != "declined" and raw.get("eventType") not in ("workingLocation", "birthday"),
        "focus": raw.get("eventType") == "focusTime" or ((raw.get("extendedProperties") or {}).get("private") or {}).get("focus") == "1"}


def between(start, end):
    """Every event that touches the time from start to end, repeating ones once for each time."""
    found, page = [], None
    while True:
        reply = google.ask("GET", EVENTS, {"timeMin": start.isoformat(), "timeMax": end.isoformat(), "singleEvents": "true", "orderBy": "startTime", "maxResults": 250, "pageToken": page})
        if reply.get("timeZone") and reply["timeZone"] != store.setting("calendar_zone"):
            store.setting("calendar_zone", reply["timeZone"])
        found += [e for e in reply.get("items", []) if e.get("status") != "cancelled" and "start" in e]
        page = reply.get("nextPageToken")
        if not page:
            break
        if len(found) >= MOST:  # part of a calendar would make busy times look free
            raise Refused("There are too many events in that period. Ask for a shorter one.")
    tz = clock.zone(calendar_zone())
    return sorted((read(e, tz) for e in found), key=lambda e: (e["start"], e["end"]))


def link(event_id):
    return f"{EVENTS}/{quote(event_id, safe='')}"


def one(event_id):
    try:
        raw = google.ask("GET", link(event_id))
    except web.Failed as problem:
        if problem.status in (404, 410):
            raise Refused("That event isn't there any more. Look at the calendar again.") from None
        raise
    if raw.get("status") == "cancelled":
        raise Refused("That event has already been cancelled.")
    return raw


def touching(events, start, end):
    return [e for e in events if e["busy"] and e["start"] < end and e["end"] > start]


def gaps(events, start, end):
    """The free stretches from start to end."""
    free, at = [], start
    for event in touching(events, start, end):
        if event["start"] > at:
            free.append((at, event["start"]))
        at = max(at, event["end"])
    return free + ([(at, end)] if at < end else [])


def openings(events, first, count, hours, weekdays, tz, earliest):
    """Free stretches inside the hours of each wanted day."""
    out = []
    begin, finish = (datetime.strptime(h, "%H:%M").time() for h in hours)
    for on in (first + timedelta(days=n) for n in range(count)):
        if on.weekday() not in weekdays:
            continue
        start, end = (datetime.combine(on, t, tzinfo=tz).astimezone(UTC) for t in (begin, finish))
        out += gaps(events, max(start, earliest), end) if end > earliest else []
    return out


def slots(stretches, minutes, tz):
    """Start times on the hour and half hour that fit."""
    out, length = [], timedelta(minutes=minutes)
    for start, end in stretches:
        here = start.astimezone(tz)
        late = timedelta(minutes=here.minute % 30, seconds=here.second, microseconds=here.microsecond)
        at = start + (timedelta(minutes=30) - late if late else timedelta())
        while at + length <= end:
            out.append(at)
            at += timedelta(minutes=30)
    return out


def span(start, end, tz):
    """Tue 2027-01-05 09:00-10:00, or with both days when it runs over midnight."""
    a, b = start.astimezone(tz), end.astimezone(tz)
    return f"{a:%a %Y-%m-%d %H:%M}-" + (f"{b:%H:%M}" if a.date() == b.date() else f"{b:%a %Y-%m-%d %H:%M}")


def when(event, tz):
    if not event["all_day"]:
        return span(event["start"], event["end"], tz)
    first, last = day(event["first"]), day(event["after"]) - timedelta(days=1)
    return f"{first:%a %Y-%m-%d}" + (f" to {last:%a %Y-%m-%d}" if last > first else "") + ", all day"
