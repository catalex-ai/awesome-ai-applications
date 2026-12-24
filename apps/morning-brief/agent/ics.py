"""Reads a calendar in ICS format: time zones, all-day events, repeats, moved and
cancelled dates. A repeat it can't work out is counted, never guessed."""
import calendar
import re
from datetime import date, datetime, timedelta, timezone
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

CODES = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]
KNOWN = {"FREQ", "INTERVAL", "COUNT", "UNTIL", "BYDAY", "BYMONTHDAY", "BYMONTH", "BYSETPOS", "WKST"}
# Outlook writes Windows names. The common ones:
WINDOWS = {"India Standard Time": "Asia/Kolkata", "GMT Standard Time": "Europe/London", "UTC": "UTC", "W. Europe Standard Time": "Europe/Berlin", "Romance Standard Time": "Europe/Paris",
           "Central European Standard Time": "Europe/Warsaw", "Central Europe Standard Time": "Europe/Budapest", "E. Europe Standard Time": "Europe/Chisinau", "FLE Standard Time": "Europe/Kiev", "GTB Standard Time": "Europe/Bucharest",
           "Russian Standard Time": "Europe/Moscow", "Turkey Standard Time": "Europe/Istanbul", "Israel Standard Time": "Asia/Jerusalem", "Arab Standard Time": "Asia/Riyadh", "Arabian Standard Time": "Asia/Dubai",
           "Pakistan Standard Time": "Asia/Karachi", "Bangladesh Standard Time": "Asia/Dhaka", "Sri Lanka Standard Time": "Asia/Colombo", "Nepal Standard Time": "Asia/Kathmandu", "SE Asia Standard Time": "Asia/Bangkok",
           "Singapore Standard Time": "Asia/Singapore", "China Standard Time": "Asia/Shanghai", "Tokyo Standard Time": "Asia/Tokyo", "Korea Standard Time": "Asia/Seoul", "AUS Eastern Standard Time": "Australia/Sydney",
           "E. Australia Standard Time": "Australia/Brisbane", "W. Australia Standard Time": "Australia/Perth", "New Zealand Standard Time": "Pacific/Auckland", "South Africa Standard Time": "Africa/Johannesburg",
           "W. Central Africa Standard Time": "Africa/Lagos", "E. Africa Standard Time": "Africa/Nairobi", "Egypt Standard Time": "Africa/Cairo", "Eastern Standard Time": "America/New_York", "Central Standard Time": "America/Chicago",
           "Mountain Standard Time": "America/Denver", "US Mountain Standard Time": "America/Phoenix", "Pacific Standard Time": "America/Los_Angeles", "Alaskan Standard Time": "America/Anchorage", "Hawaiian Standard Time": "Pacific/Honolulu",
           "Atlantic Standard Time": "America/Halifax", "E. South America Standard Time": "America/Sao_Paulo", "Argentina Standard Time": "America/Argentina/Buenos_Aires"}


class Unreadable(ValueError):
    pass


def field(line):
    """NAME;PARAM=x;PARAM="y:z":value as (name, params, value)."""
    found = re.match(r'([A-Za-z0-9-]+)((?:;[A-Za-z0-9-]+=(?:"[^"]*"|[^";:]*)(?:,(?:"[^"]*"|[^";:]*))*)*):(.*)', line, re.S)
    if not found:
        return "", {}, ""
    return found[1].upper(), {k.upper(): v.strip('"') for k, v in re.findall(r';([A-Za-z0-9-]+)=("[^"]*"|[^";:]*)', found[2])}, found[3]


def zone(name, own):
    if not name:
        return own
    try:
        return ZoneInfo(WINDOWS.get(name, name.split("/freeassociation.sourceforge.net/")[-1].lstrip("/")))
    except (ZoneInfoNotFoundError, ValueError, OSError):
        raise Unreadable(f"time zone {name}") from None


def when(params, value, own):
    """A date, or a time with its zone. A time without one is on the person's own clock."""
    value = value.strip()
    try:
        if re.fullmatch(r"\d{8}", value):
            return datetime.strptime(value, "%Y%m%d").date()
        moment = datetime.strptime(value.rstrip("Z"), "%Y%m%dT%H%M%S")
    except ValueError:
        raise Unreadable(value) from None
    return moment.replace(tzinfo=timezone.utc if value.endswith("Z") else zone(params.get("TZID"), own))


def length(value):
    parts = re.fullmatch(r"\+?P(?:(\d+)W)?(?:(\d+)D)?(?:T(?:(\d+)H)?(?:(\d+)M)?(?:(\d+)S)?)?", value.strip())
    if not parts:
        raise Unreadable(value)
    weeks, days, hours, minutes, seconds = (int(p or 0) for p in parts.groups())
    return timedelta(weeks=weeks, days=days, hours=hours, minutes=minutes, seconds=seconds)


def words(value):
    return re.sub(r"\s+", " ", re.sub(r"\\([nN,;\\])", lambda m: " " if m[1] in "nN" else m[1], value)).strip()[:200]


def plus_months(year, month, n):
    month += n - 1
    return year + month // 12, month % 12 + 1


def in_month(year, month, rule, first):
    """The days one month gives."""
    size = calendar.monthrange(year, month)[1]
    days = [date(year, month, d) for d in range(1, size + 1)]
    if "BYMONTHDAY" in rule:
        wanted = {int(d) if int(d) > 0 else size + 1 + int(d) for d in rule["BYMONTHDAY"].split(",")}
        days = [d for d in days if d.day in wanted]
    if "BYDAY" in rule:
        chosen = set()
        for code in rule["BYDAY"].split(","):
            nth, name = re.fullmatch(r"([+-]?\d+)?(MO|TU|WE|TH|FR|SA|SU)", code).groups()
            same = [date(year, month, d) for d in range(1, size + 1) if date(year, month, d).weekday() == CODES.index(name)]
            at = int(nth or 0)
            chosen |= set(same if not at else same[at - 1:at] if at > 0 else same[at:][:1] if -at <= len(same) else [])
        days = [d for d in days if d in chosen]
    if "BYDAY" not in rule and "BYMONTHDAY" not in rule:
        days = [d for d in days if d.day == first.day]
    return days


def repeats(rule, first, start, end):
    """The dates a rule gives from start to end, in order. first is the event's own date."""
    if set(rule) - KNOWN or not all(rule.values()):
        raise Unreadable("repeat rule")
    kind, step = rule.get("FREQ"), int(rule.get("INTERVAL", 1))
    count, place = int(rule.get("COUNT", 0)), [int(p) for p in rule.get("BYSETPOS", "").split(",") if p]
    months = {int(m) for m in rule.get("BYMONTH", "").split(",") if m}
    if step < 1 or kind not in ("DAILY", "WEEKLY", "MONTHLY", "YEARLY") or kind == "YEARLY" and not months and ("BYDAY" in rule or "BYMONTHDAY" in rule):
        raise Unreadable("repeat rule")
    begins = CODES.index(rule.get("WKST", "MO"))
    week = first - timedelta(days=(first.weekday() - begins) % 7)
    # Without a count, go straight to the part that matters.
    gone = {"DAILY": (start - first).days, "WEEKLY": (start - week).days // 7, "MONTHLY": (start.year - first.year) * 12 + start.month - first.month, "YEARLY": start.year - first.year}[kind]
    n = 0 if count else max(0, gone // step)
    made = 0
    while True:
        if kind == "DAILY":
            head = first + timedelta(days=n * step)
            days = [d for d in [head] if "BYDAY" not in rule or CODES[d.weekday()] in rule["BYDAY"].split(",")]
            days = [d for d in days if "BYMONTHDAY" not in rule or d.day in (int(x) if int(x) > 0 else calendar.monthrange(d.year, d.month)[1] + 1 + int(x) for x in rule["BYMONTHDAY"].split(","))]
        elif kind == "WEEKLY":
            head = week + timedelta(weeks=n * step)
            names = rule["BYDAY"].split(",") if "BYDAY" in rule else [CODES[first.weekday()]]
            days = [d for d in (head + timedelta(days=i) for i in range(7)) if CODES[d.weekday()] in names]
        elif kind == "MONTHLY":
            year, month = plus_months(first.year, first.month, n * step)
            head, days = date(year, month, 1), in_month(year, month, rule, first)
        else:
            head = date(first.year + n * step, 1, 1)
            days = [d for m in sorted(months or {first.month}) for d in in_month(head.year, m, rule, first)]
        if head > end:
            return
        days = [d for d in days if not months or d.month in months]
        if place:
            days = sorted({days[p - 1 if p > 0 else p] for p in place if 0 < abs(p) <= len(days)})
        for on in days:
            if on < first:
                continue
            made += 1
            if on > end or count and made > count:
                return
            if on >= start:
                yield on
        n += 1


def blocks(text):
    """Each event as {NAME: [(params, value), ...]}."""
    event, inside = None, 0
    for line in re.sub(r"\r?\n[ \t]", "", text).splitlines():
        name, params, value = field(line)
        if name == "BEGIN" and value.upper() == "VEVENT":
            event, inside = {}, 0
        elif event is None:
            continue
        elif name == "BEGIN":
            inside += 1  # an alarm inside the event
        elif name == "END" and value.upper() != "VEVENT":
            inside -= 1
        elif name == "END":
            yield event
            event = None
        elif not inside and name:
            event.setdefault(name, []).append((params, value))


def key(moment):
    return moment.astimezone(timezone.utc) if isinstance(moment, datetime) else moment


def events(text, first, last, own):
    """(events from the day first to the day last, how many couldn't be read), on the person's clock."""
    if "BEGIN:VCALENDAR" not in text[:2000].upper():
        raise Unreadable("That isn't a calendar.")
    found, unread, moved = [], 0, {}
    everything = list(blocks(text))
    for event in everything:  # a changed date replaces the one the rule would give
        if "RECURRENCE-ID" in event and "UID" in event:
            try:
                moved.setdefault(event["UID"][0][1], set()).add(key(when(*event["RECURRENCE-ID"][0], own)))
            except Unreadable:
                pass
    window = (datetime(first.year, first.month, first.day, tzinfo=own), datetime(last.year, last.month, last.day, tzinfo=own) + timedelta(days=1))
    for event in everything:
        try:
            if event.get("STATUS", [({}, "")])[0][1].upper() == "CANCELLED":
                continue
            start = when(*event["DTSTART"][0], own)
            timed = isinstance(start, datetime)
            if "DTEND" in event:
                lasts = key(when(*event["DTEND"][0], own)) - key(start)
            else:
                lasts = length(event["DURATION"][0][1]) if "DURATION" in event else timedelta(0 if timed else 1)
            begin = start.date() if timed else start
            if "RRULE" in event and "RECURRENCE-ID" not in event:
                rule = dict(p.split("=", 1) for p in event["RRULE"][0][1].strip().upper().split(";") if p)
                days = repeats(rule, begin, first - timedelta(days=lasts.days + 2), last + timedelta(days=2))
                times = [datetime.combine(d, start.timetz()) if timed else d for d in days]
                if "UNTIL" in rule:
                    until = when({}, rule["UNTIL"], start.tzinfo if timed else own)
                    times = [t for t in times if (key(t) <= key(until) if timed and isinstance(until, datetime) else (t.date() if timed else t) <= (until.date() if isinstance(until, datetime) else until))]
            else:
                times = [start]
            times += [when(p, v, own) for p, values in event.get("RDATE", []) for v in values.split(",")]
            skip = {key(when(p, v, own)) for p, values in event.get("EXDATE", []) for v in values.split(",")}
            if "RECURRENCE-ID" not in event:
                skip |= moved.get(event.get("UID", [({}, "")])[0][1], set())
            for at in times:
                if key(at) in skip:
                    continue
                if timed:
                    a, b = at.astimezone(own), (key(at) + lasts).astimezone(own)
                    if not (a < window[1] and (b > window[0] or a == b >= window[0])):
                        continue
                    found.append({"title": words(event.get("SUMMARY", [({}, "")])[0][1]) or "(no title)", "place": words(event.get("LOCATION", [({}, "")])[0][1]), "all_day": False, "start": a, "end": b})
                elif at <= last and at + lasts > first:
                    found.append({"title": words(event.get("SUMMARY", [({}, "")])[0][1]) or "(no title)", "place": words(event.get("LOCATION", [({}, "")])[0][1]), "all_day": True, "start": at, "end": at + lasts})
        except (Unreadable, ValueError, KeyError, AttributeError, OverflowError, TypeError):
            unread += 1
    return found, unread
