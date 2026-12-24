"""A small stand-in for Google Calendar, with the parts of its behaviour this app relies on."""
from datetime import datetime, timedelta, timezone
from urllib.parse import unquote
from zoneinfo import ZoneInfo

from kit import web

CODES = ["MO", "TU", "WE", "TH", "FR", "SA", "SU"]


class FakeGoogle:
    def __init__(self, zone="Asia/Kolkata"):
        self.zone, self.events, self.calls, self.mail, self.version, self.down = zone, {}, [], [], 0, False

    def put(self, event_id, start, end, summary="Busy", **more):
        side = lambda t: {"date": t} if len(t) == 10 else {"dateTime": t if t[-6] in "+-" else datetime.fromisoformat(t).replace(tzinfo=ZoneInfo(more.get("tz", self.zone))).isoformat(), "timeZone": more.get("tz", self.zone)}
        self.version += 1
        self.events[event_id] = {"id": event_id, "etag": str(self.version), "status": "confirmed", "summary": summary, "start": side(start), "end": side(end),
                                 "organizer": {"email": "owner@example.com", "self": True}, **{k: v for k, v in more.items() if k != "tz"}}

    def moment(self, side):
        return datetime.fromisoformat(side["dateTime"]).astimezone(timezone.utc) if side.get("dateTime") else datetime.fromisoformat(side["date"]).replace(tzinfo=ZoneInfo(self.zone)).astimezone(timezone.utc)

    def times(self, event):
        """The event, or each time a repeating one falls in the next months, as Google's singleEvents does."""
        rule = dict(p.split("=") for p in (event.get("recurrence") or ["RRULE:"])[0][6:].split(";") if p)
        if not rule:
            return [event]
        tz, out = ZoneInfo(event["start"]["timeZone"]), []
        start, end = (datetime.fromisoformat(event[k]["dateTime"]).astimezone(tz).replace(tzinfo=None) for k in ("start", "end"))
        for n in range(200):
            a, b = (t + timedelta(days=n) for t in (start, end))
            if rule["FREQ"] == "WEEKLY" and CODES[a.weekday()] not in rule["BYDAY"].split(","):
                continue
            if "UNTIL" in rule and a.replace(tzinfo=tz).astimezone(timezone.utc).strftime("%Y%m%dT%H%M%SZ") > rule["UNTIL"]:
                break
            one = f"{event['id']}_{a.replace(tzinfo=tz).astimezone(timezone.utc):%Y%m%dT%H%M%SZ}"
            out.append(self.events.get(one) or {**{k: v for k, v in event.items() if k != "recurrence"}, "id": one, "recurringEventId": event["id"],
                       **{k: {"dateTime": t.replace(tzinfo=tz).isoformat(), "timeZone": tz.key} for k, t in (("start", a), ("end", b))}})
        return out

    def find(self, event_id):
        for event in list(self.events.values()):
            for one in [event, *self.times(event)]:
                if one["id"] == event_id:
                    return one
        raise web.Failed("Google refused that (404).", 404)

    def ask(self, method, url, query=None, body=None):
        self.calls.append((method, url, query, body))
        if self.down:
            raise web.Failed("Google can't be reached right now.")
        name = unquote(url.split("/events", 1)[1].lstrip("/"))
        if method == "GET" and not name:
            low, high = (datetime.fromisoformat(query[k]) for k in ("timeMin", "timeMax"))
            found = [o for e in list(self.events.values()) if "recurringEventId" not in e for o in self.times(e)]
            found = [e for e in found if e["status"] != "cancelled" and self.moment(e["start"]) < high and self.moment(e["end"]) > low]
            size, at = 3, int(query.get("pageToken") or 0)  # tiny pages, so paging is always used
            return {"timeZone": self.zone, "items": sorted(found, key=lambda e: self.moment(e["start"]))[at:at + size], **({"nextPageToken": str(at + size)} if len(found) > at + size else {})}
        if method == "GET":
            return self.find(name)
        self.version += 1
        if method == "POST":
            if body["id"] in self.events:
                raise web.Failed("Google refused that (409).", 409)
            event = self.events[body["id"]] = {"etag": "", "status": "confirmed", "organizer": {"email": "owner@example.com", "self": True}, **body}
        else:
            event = self.events[name] = {**self.find(name), **(body or {"status": "cancelled"})}
        event.update({k: {a: b for a, b in event[k].items() if b} for k in ("start", "end")})
        event["etag"] = str(self.version)
        if query["sendUpdates"] == "all":
            self.mail.append((method, event["summary"], [g["email"] for g in event.get("attendees", [])]))
        return event
