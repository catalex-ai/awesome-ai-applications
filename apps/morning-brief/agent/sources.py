"""Where a brief's facts come from: weather, feeds, calendar links, Google. Each either
gives facts or raises Refused with a short reason, so a brief can leave it out."""
import html
import ipaddress
import re
import socket
import urllib.error
import urllib.request
import xml.etree.ElementTree as ET
from datetime import datetime, timedelta, timezone
from email.utils import parsedate_to_datetime
from urllib.parse import parse_qs, quote_plus, urljoin, urlparse

import ics
from kit import google, web
from kit.mcp import Refused

PLACES, FORECAST = "https://geocoding-api.open-meteo.com/v1/search", "https://api.open-meteo.com/v1/forecast"
NEWS = "https://www.bing.com/news/search?q={}&format=rss"
LIMIT = 10_000_000
SKY = {0: "clear", 1: "mostly clear", 2: "partly cloudy", 3: "cloudy", 45: "fog", 48: "freezing fog", 51: "light drizzle", 53: "drizzle", 55: "heavy drizzle", 56: "freezing drizzle", 57: "freezing drizzle",
       61: "light rain", 63: "rain", 65: "heavy rain", 66: "freezing rain", 67: "freezing rain", 71: "light snow", 73: "snow", 75: "heavy snow", 77: "snow grains", 80: "light showers", 81: "showers",
       82: "heavy showers", 85: "snow showers", 86: "heavy snow showers", 95: "thunderstorms", 96: "thunderstorms with hail", 99: "thunderstorms with hail"}


def secure(link):
    """A link from a person, as https to a public site. Never this Mac or its network."""
    link = re.sub(r"^(webcal|http)://", "https://", link.strip(), flags=re.I)
    parts = urlparse(link)
    try:
        port = parts.port
    except ValueError:
        port = -1
    if parts.scheme != "https" or not parts.hostname or parts.username or port not in (None, 443) or len(link) > 2000 or re.search(r"\s", link):
        raise Refused("I need a normal web link that starts with https://.")
    try:
        found = {a[4][0] for a in socket.getaddrinfo(parts.hostname, 443, proto=socket.IPPROTO_TCP)}
    except OSError:
        raise Refused("that site can't be found") from None
    if not found or not all(ipaddress.ip_address(a.split("%")[0]).is_global for a in found):
        raise Refused("that link isn't on the public internet")
    return link


def fetch(link):
    """The text behind a public link. Each redirect is checked like the link itself."""
    for _ in range(5):
        link = secure(link)
        try:
            with urllib.request.build_opener(web._Stay).open(urllib.request.Request(link, headers={"User-Agent": "Morning Brief (personal feed reader)"}), timeout=15) as reply:
                data = reply.read(LIMIT + 1)
        except urllib.error.HTTPError as problem:
            if problem.code in (301, 302, 303, 307, 308) and problem.headers.get("Location"):
                link = urljoin(link, problem.headers["Location"])
                continue
            raise Refused(f"the site refused ({problem.code})") from None
        except (OSError, ValueError):
            raise Refused("the site can't be reached") from None
        if len(data) > LIMIT:
            raise Refused("it is too big to read")
        return data
    raise Refused("the link keeps redirecting")


def calendar(link, first, last, own):
    data = fetch(link)
    try:
        return ics.events(data.decode("utf-8-sig", "replace"), first, last, own)
    except ics.Unreadable:
        raise Refused("the link doesn't give a calendar") from None


def plain(text):
    return re.sub(r"\s+", " ", html.unescape(re.sub(r"<[^>]*>", " ", html.unescape(text or "")))).strip()[:200]


def direct(link):
    """The story's own address, when a news search wraps it in one of its own."""
    parts = urlparse(link.strip())
    if (parts.hostname or "") == "www.bing.com" and parts.path == "/news/apiclick.aspx":
        return parse_qs(parts.query).get("url", [""])[0]
    return link.strip()


def dated(text):
    try:
        moment = parsedate_to_datetime(text)
    except (TypeError, ValueError, IndexError):
        try:
            moment = datetime.fromisoformat((text or "").strip().replace("Z", "+00:00"))
        except ValueError:
            return None
    return moment if moment.tzinfo else moment.replace(tzinfo=timezone.utc)


def stories(data, now=None):
    """Titles, short descriptions, links and dates from RSS or Atom, two days old at most, in the feed's order."""
    if b"<!ENTITY" in data or b"\0" in data:  # tricks that make a small file huge
        raise Refused("the feed can't be read")
    try:
        root = ET.fromstring(data)
    except (ET.ParseError, ValueError, LookupError):
        raise Refused("the feed can't be read") from None
    oldest, out = (now or datetime.now(timezone.utc)) - timedelta(days=2), []
    for item in root.iter():
        if item.tag.rsplit("}", 1)[-1] not in ("item", "entry"):
            continue
        parts = {}
        for child in item:
            name = child.tag.rsplit("}", 1)[-1]
            if name == "link" and child.get("href") and child.get("rel", "alternate") != "alternate":
                continue
            parts.setdefault(name, child.get("href") or child.text or "")
        title, link = plain(parts.get("title")), direct(parts.get("link") or "")
        moment = dated(parts.get("pubDate") or parts.get("published") or parts.get("updated") or parts.get("date"))
        if title and re.fullmatch(r"https?://[^\s<>\"]+", link) and (not moment or moment >= oldest):
            gist = plain(parts.get("description") or parts.get("summary"))
            out.append({"title": title, "link": link, "at": moment, "from": plain(parts.get("Source"))[:60], "gist": "" if gist == title else gist})
    return out


def news(kind, value):
    return stories(fetch(value if kind == "feed" else NEWS.format(quote_plus(value))))


def places(name):
    return web.ask("The weather service", "GET", PLACES, query={"name": name, "count": 5, "language": "en"}).get("results") or []


def weather(person, day):
    """One line about a day, 0 for today and 1 for tomorrow, compared with the day before."""
    hot = person["units"] == "F"
    got = web.ask("The weather service", "GET", FORECAST, query={
        "latitude": person["lat"], "longitude": person["lon"], "timezone": person["zone"], "past_days": 1, "forecast_days": 2, "temperature_unit": "fahrenheit" if hot else "celsius",
        "daily": "weather_code,temperature_2m_max,temperature_2m_min,precipitation_probability_max,wind_gusts_10m_max,sunrise,sunset", "hourly": "precipitation_probability"})
    try:
        d = {k: v[1 + day] for k, v in got["daily"].items()}
        low, high, before, chance = d["temperature_2m_min"], d["temperature_2m_max"], got["daily"]["temperature_2m_max"][day], d["precipitation_probability_max"]
        line = f"{SKY.get(d['weather_code'], 'weather not described')}, {low:.0f} to {high:.0f}°{person['units']}"
        change = high - before
        if abs(change) >= (5 if hot else 3):
            line += f", {abs(change):.0f} degrees {'warmer' if change > 0 else 'cooler'} than the day before"
        if chance is not None:
            wet = [t for t, p in zip(got["hourly"]["time"], got["hourly"]["precipitation_probability"]) if t[:10] == d["time"] and (p or 0) >= 50]
            line += f". Chance of rain or snow {chance}%" + (f", likely from about {wet[0][11:]}" if wet else "")
        if (d["wind_gusts_10m_max"] or 0) >= 50:
            line += f". Strong wind, gusts of {d['wind_gusts_10m_max']:.0f} km/h"
        return f"{line}. Sunrise {d['sunrise'][11:]}, sunset {d['sunset'][11:]}."
    except (KeyError, IndexError, TypeError):
        raise Refused("the weather service gave an answer I can't read") from None


def google_calendar(first, last, own):
    start, end = (datetime(d.year, d.month, d.day, tzinfo=own) for d in (first, last + timedelta(days=1)))
    out = []
    for e in google.pages(google.CALENDAR + "/calendars/primary/events", "items", {"timeMin": start.isoformat(), "timeMax": end.isoformat(), "singleEvents": "true", "orderBy": "startTime", "maxResults": 250}):
        if any(g.get("self") and g.get("responseStatus") == "declined" for g in e.get("attendees") or []) or e.get("eventType") in ("workingLocation", "birthday"):
            continue
        all_day = bool(e["start"].get("date"))
        a, b = (datetime.strptime(e[k]["date"], "%Y-%m-%d").date() if all_day else datetime.fromisoformat(e[k]["dateTime"].replace("Z", "+00:00")).astimezone(own) for k in ("start", "end"))
        out.append({"title": (e.get("summary") or "(no title)")[:200], "place": (e.get("location") or "")[:200], "all_day": all_day, "start": a, "end": b})
    return out


def important_mail(now=None):
    """(sender, subject) of unread mail Gmail marks important, from the last two days. Never the text of a message."""
    found = google.ask("GET", google.GMAIL + "/messages", {"labelIds": ["INBOX", "UNREAD", "IMPORTANT"], "maxResults": 6}).get("messages") or []
    out, oldest = [], ((now or datetime.now(timezone.utc)) - timedelta(days=2)).timestamp() * 1000
    for message in found:
        got = google.ask("GET", f"{google.GMAIL}/messages/{message['id']}", {"format": "metadata", "metadataHeaders": ["From", "Subject"]})
        if int(got.get("internalDate", 0)) >= oldest:
            head = {h["name"].lower(): h["value"] for h in (got.get("payload") or {}).get("headers") or []}
            out.append((re.sub(r"\s*<[^>]*>", "", head.get("from", "")).strip('" ')[:80] or "unknown sender", plain(head.get("subject")) or "(no subject)"))
    return out
