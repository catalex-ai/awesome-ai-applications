"""Morning Brief: calendars read correctly, failures named and never filled in, and one brief per person."""
import importlib.util
import json
import os
import socket
import sys
import tempfile
import time
import unittest
import urllib.error
from datetime import date, datetime, timedelta, timezone
from email.message import Message
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

APP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APP.parents[1]), str(APP / "agent")]
from kit import clock, google, keys, mcp, people, store, web  # noqa: E402

spec = importlib.util.spec_from_file_location("morning_brief", APP / "agent/server.py")
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)
import ics  # noqa: E402
import sources  # noqa: E402

KOLKATA = ZoneInfo("Asia/Kolkata")


def cal(*events):
    return "BEGIN:VCALENDAR\r\n" + "".join("BEGIN:VEVENT\r\n" + e.replace("\n", "\r\n") + "\r\nEND:VEVENT\r\n" for e in events) + "END:VCALENDAR\r\n"


class CalendarFileTest(unittest.TestCase):
    def days(self, rule, start="20270104T090000", first=date(2027, 1, 1), last=date(2027, 12, 31), more=""):
        found, unread = ics.events(cal(f"UID:a\nSUMMARY:x\nDTSTART:{start}\nDURATION:PT30M\nRRULE:{rule}{more}"), first, last, KOLKATA)
        self.assertEqual(unread, 0)
        return [e["start"].strftime("%m-%d") for e in found]

    def test_repeats(self):
        self.assertEqual(self.days("FREQ=DAILY;INTERVAL=3;COUNT=4"), ["01-04", "01-07", "01-10", "01-13"])
        self.assertEqual(self.days("FREQ=WEEKLY;BYDAY=MO,WE;UNTIL=20270113T033000Z"), ["01-04", "01-06", "01-11", "01-13"])
        self.assertEqual(self.days("FREQ=WEEKLY;INTERVAL=2;COUNT=3"), ["01-04", "01-18", "02-01"])
        self.assertEqual(self.days("FREQ=MONTHLY;BYDAY=2TU;COUNT=3"), ["01-12", "02-09", "03-09"])
        self.assertEqual(self.days("FREQ=MONTHLY;BYDAY=-1FR;COUNT=2"), ["01-29", "02-26"])
        self.assertEqual(self.days("FREQ=MONTHLY;BYMONTHDAY=-1;COUNT=2"), ["01-31", "02-28"])
        self.assertEqual(self.days("FREQ=MONTHLY;BYDAY=MO,TU,WE,TH,FR;BYSETPOS=-1;COUNT=2"), ["01-29", "02-26"])
        self.assertEqual(self.days("FREQ=MONTHLY;COUNT=3", start="20270131T090000"), ["01-31", "03-31", "05-31"])
        self.assertEqual(self.days("FREQ=YEARLY;BYMONTH=3;BYDAY=-1SU", start="20200329T090000"), ["03-28"])
        self.assertEqual(self.days("FREQ=DAILY;BYDAY=SA,SU;COUNT=2", start="20270102T090000"), ["01-02", "01-03"])

    def test_a_long_running_repeat_is_quick_and_right(self):
        begun = time.time()
        self.assertEqual(self.days("FREQ=WEEKLY;INTERVAL=2;BYDAY=TH", start="19990107T090000", first=date(2027, 1, 1), last=date(2027, 1, 31)),
                         [d.strftime("%m-%d") for d in (date(1999, 1, 7) + timedelta(days=14 * n) for n in range(800)) if d.year == 2027 and d.month == 1])
        self.assertLess(time.time() - begun, 1)

    def test_moved_cancelled_and_skipped_dates(self):
        text = cal("UID:a\nSUMMARY:Class\nDTSTART;TZID=Asia/Kolkata:20270104T090000\nDTEND;TZID=Asia/Kolkata:20270104T100000\nRRULE:FREQ=DAILY;COUNT=5\nEXDATE;TZID=Asia/Kolkata:20270105T090000",
                   "UID:a\nSUMMARY:Class (moved)\nRECURRENCE-ID;TZID=Asia/Kolkata:20270106T090000\nDTSTART;TZID=Asia/Kolkata:20270106T150000\nDTEND;TZID=Asia/Kolkata:20270106T160000",
                   "UID:a\nSTATUS:CANCELLED\nRECURRENCE-ID;TZID=Asia/Kolkata:20270107T090000\nDTSTART;TZID=Asia/Kolkata:20270107T090000")
        found, _ = ics.events(text, date(2027, 1, 4), date(2027, 1, 10), KOLKATA)
        self.assertEqual(sorted(f"{e['start']:%d %H} {e['title']}" for e in found), ["04 09 Class", "06 15 Class (moved)", "08 09 Class"])

    def test_zones_summer_time_and_outlook_names(self):
        for name in ("Europe/London", "GMT Standard Time", '"GMT Standard Time"'):
            text = cal(f"UID:a\nSUMMARY:Call\nDTSTART;TZID={name}:20270301T090000\nDTEND;TZID={name}:20270301T093000\nRRULE:FREQ=DAILY")
            for on, hour in ((date(2027, 3, 26), "14:30"), (date(2027, 3, 29), "13:30")):  # the clocks change on the 28th
                (event,), _ = ics.events(text, on, on, KOLKATA)
                self.assertEqual(f"{event['start']:%H:%M}", hour)

    def test_all_day_folding_and_escapes(self):
        text = cal("UID:a\nSUMMARY:A long\\, long na\n me\\; yes\nDTSTART;VALUE=DATE:20270104\nDTEND;VALUE=DATE:20270106\nBEGIN:VALARM\nSUMMARY:no\nEND:VALARM", "UID:b\nSUMMARY:One day\nDTSTART;VALUE=DATE:20270105")
        found, _ = ics.events(text, date(2027, 1, 5), date(2027, 1, 5), KOLKATA)
        self.assertEqual([e["title"] for e in found], ["A long, long name; yes", "One day"])
        self.assertEqual(ics.events(text, date(2027, 1, 6), date(2027, 1, 6), KOLKATA)[0], [])

    def test_what_it_cannot_read_is_counted(self):
        text = cal("UID:a\nDTSTART:20270104T090000\nRRULE:FREQ=YEARLY;BYWEEKNO=3", "UID:b\nDTSTART;TZID=Moon/Base:20270104T090000", "UID:c\nSUMMARY:no start", "UID:d\nDTSTART:20270104T090000\nSUMMARY:Fine")
        found, unread = ics.events(text, date(2027, 1, 4), date(2027, 1, 4), KOLKATA)
        self.assertEqual(([e["title"] for e in found], unread), (["Fine"], 3))


def sky(**more):
    days = ["2027-01-03", "2027-01-04", "2027-01-05"]
    return {"daily": {"time": days, "weather_code": [0, 63, 0], "temperature_2m_max": [30, 24, 25], "temperature_2m_min": [15, 14, 13], "precipitation_probability_max": [0, 80, 0],
                      "wind_gusts_10m_max": [10, 60, 10], "sunrise": [d + "T07:05" for d in days], "sunset": [d + "T18:10" for d in days]},
            "hourly": {"time": [f"{d}T{h:02}:00" for d in days for h in range(24)], "precipitation_probability": [80 if d == days[1] and h >= 15 else 0 for d in days for h in range(24)]}, **more}


PUNE = {"name": "Pune", "admin1": "Maharashtra", "country": "India", "country_code": "IN", "latitude": 18.5, "longitude": 73.8, "timezone": "Asia/Kolkata"}
BOSTON = [{"name": "Boston", "admin1": "England", "country": "United Kingdom", "country_code": "GB", "latitude": 53, "longitude": 0, "timezone": "Europe/London"},
          {"name": "Boston", "admin1": "Massachusetts", "country": "United States", "country_code": "US", "latitude": 42, "longitude": -71, "timezone": "America/New_York"}]


class BriefTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.chain, self.pages, self.sky = {}, {}, sky()
        self.clock = datetime(2027, 1, 4, 7, 30, tzinfo=KOLKATA)

        def ask(service, method, url, headers=None, query=None, **_):
            if url == sources.PLACES:
                return {"results": BOSTON if query["name"] == "Boston" else [PUNE] if query["name"] == "Pune" else None}
            if isinstance(self.sky, Exception):
                raise self.sky
            return self.sky

        def fetch(link):
            got = self.pages.get(link, mcp.Refused("the site can't be reached"))
            if isinstance(got, Exception):
                raise got
            return got.encode()
        for patch in (mock.patch.object(store, "HOME", Path(folder.name)), mock.patch.object(people, "_acting", None), mock.patch.object(web, "ask", ask), mock.patch.object(sources, "fetch", fetch),
                      mock.patch.object(sources, "secure", lambda link: link), mock.patch.object(keys, "load", lambda name: self.chain.get(name)), mock.patch.object(keys, "save", self.chain.__setitem__),
                      mock.patch.object(keys, "forget", lambda name: self.chain.pop(name, None)), mock.patch.object(server, "now", lambda person: self.clock.astimezone(server.zone(person))),
                      mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": "ct_a"})):
            patch.start()
            self.addCleanup(patch.stop)
        store.setting("timezone", "Asia/Kolkata")

    def as_(self, ref):
        return mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": ref})

    def ok(self, name, /, **arguments):
        text, failed = mcp.call(name, arguments)
        self.assertFalse(failed, text)
        return text

    def refused(self, name, /, **arguments):
        text, failed = mcp.call(name, arguments)
        self.assertTrue(failed, text)
        return text

    def feed(self, *titles, at="Sun, 03 Jan 2027 20:00:00 GMT"):
        return "<rss><channel><title>Site</title>" + "".join(f"<item><title>{t}</title><link>https://news.example/{t.replace(' ', '-')}</link><pubDate>{at}</pubDate></item>" for t in titles) + "</channel></rss>"

    def full(self):
        self.pages["https://cal.example/secret-token.ics"] = cal("UID:a\nSUMMARY:Standup\nLOCATION:Room 2\nDTSTART;TZID=Asia/Kolkata:20270104T093000\nDTEND;TZID=Asia/Kolkata:20270104T100000", "UID:b\nSUMMARY:Holiday\nDTSTART;VALUE=DATE:20270104",
                                                                 "UID:c\nSUMMARY:Dentist\nDTSTART:20270105T040000Z\nDTEND:20270105T043000Z")
        self.pages["https://site.example/feed"] = self.feed("Moon base", "Sun news", "Tides", "Dark matter", "Third")
        self.ok("about_me", name="Asha", place="Pune")
        self.ok("add_calendar", link="https://cal.example/secret-token.ics", label="Home")
        with mock.patch.object(sources, "datetime", mock.Mock(wraps=datetime, now=lambda tz=None: self.clock)):
            self.ok("follow", feed="https://site.example/feed")
        for text, day in (("Pay rent", "2027-01-04"), ("Old thing", "2027-01-02"), ("Later", "2027-01-05"), ("Someday", "")):
            self.ok("add_task", text=text, day=day)
        self.ok("add_birthday", name="Ravi", day="1990-01-06")

    def brief(self, which="brief"):
        with mock.patch.object(sources, "datetime", mock.Mock(wraps=datetime, now=lambda tz=None: self.clock)):
            return self.ok(which)

    def test_a_full_morning(self):
        self.full()
        text = self.brief()
        self.assertIn("Monday 04 January 2027, 07:30, for Asha", text)
        self.assertIn("rain, 14 to 24°C, 6 degrees cooler than the day before. Chance of rain or snow 80%, likely from about 15:00. Strong wind, gusts of 60 km/h. Sunrise 07:05", text)
        self.assertIn("CALENDAR\nall day Holiday\n09:30-10:00 Standup at Room 2\nTO DO\nOld thing (from 2027-01-02)\nPay rent\nNo date: Someday\nBIRTHDAYS\nRavi turns 37: Wednesday 06 January\nNEWS\n", text)
        self.assertIn("Moon base https://news.example/Moon-base", text)
        for absent in ("Third", "Later", "Dentist", "LEFT OUT", "secret-token"):
            self.assertNotIn(absent, text)

    def test_the_evening_looks_at_tomorrow(self):
        self.full()
        self.ok("finish_task", number=1)
        with store.change() as db:
            db.execute("UPDATE tasks SET done=? WHERE id=1", (self.clock.timestamp() + 60,))
        text = self.brief("evening")
        self.assertIn("DONE TODAY\nPay rent\nSTILL OPEN FROM TODAY OR BEFORE\nOld thing\nCALENDAR TOMORROW, TUESDAY\n09:30-10:00 Dentist\nTO DO TOMORROW\nLater", text)
        self.assertIn("clear, 13 to 25°C", text)

    def test_what_fails_is_named_and_nothing_takes_its_place(self):
        self.full()
        self.pages.clear()
        self.sky = web.Failed("The weather service can't be reached right now.")
        text = self.brief()
        self.assertIn("LEFT OUT", text)
        for note in ("Weather in Pune: The weather service can't be reached", "Home: the site can't be reached", "News from https://site.example/feed: the site can't be reached"):
            self.assertIn(note, text)
        for heading in ("CALENDAR", "WEATHER IN", "\nNEWS\n"):
            self.assertNotIn(heading, text)
        self.assertIn("Pay rent", text)
        self.sky = {"daily": {}}
        self.assertIn("gave an answer I can't read", self.brief())

    def test_the_same_story_is_not_sent_on_two_days(self):
        self.full()
        self.assertEqual(self.brief().count("news.example"), 4)
        self.assertIn("Moon base", self.brief())  # asked again the same day
        self.clock += timedelta(days=1)
        text = self.brief()
        self.assertNotIn("Moon base", text)
        self.assertIn("Third", text)

    def test_each_person_has_their_own(self):
        self.full()
        self.ok("plan", which="morning", at="07:30")
        with self.as_("ct_b"):
            self.assertIn("Calendars: none", self.ok("my_brief"))
            text = self.ok("brief")
            self.assertIn("Nothing is set up", text)
            for name, more in (("finish_task", {"number": 1}), ("remove", {"what": "news", "number": 1}), ("remove", {"what": "birthday", "number": 1}), ("remove", {"what": "task", "number": 1}), ("remove_calendar", {"label": "Home"}), ("unschedule", {"number": 1})):
                self.refused(name, **more)
            self.ok("forget_me", sure=True)
        self.assertIn("Standup", self.brief())
        self.assertIn("Morning message: 07:30, daily, Asia/Kolkata", self.ok("my_brief"))

    def test_the_private_link_never_comes_back(self):
        self.full()
        self.assertEqual(list(self.chain), ["calendar ct_a"])
        for text in (self.ok("my_brief"), self.brief(), self.ok("scheduled")):
            self.assertNotIn("secret-token", text)
        for file in (store.HOME / "data").iterdir():
            self.assertNotIn(b"secret-token", file.read_bytes())

    def test_one_morning_message_that_moves_with_the_person(self):
        self.ok("about_me", place="Pune")
        self.ok("plan", which="morning", at="07:30", days="mon-fri")
        self.ok("plan", which="morning", at="08:00")
        self.ok("plan", which="evening", at="21:00")
        self.assertEqual(len(store.rows("SELECT * FROM kit_jobs")), 2)
        self.assertIn("Massachusetts", self.ok("about_me", place="Boston, USA"))
        self.assertEqual({(j["at"], j["zone"], datetime.fromtimestamp(j["next"], ZoneInfo("America/New_York")).strftime("%H:%M")) for j in store.rows("SELECT * FROM kit_jobs")},
                         {("08:00", "America/New_York", "08:00"), ("21:00", "America/New_York", "21:00")})
        self.assertIn("°F", self.brief())
        self.ok("plan", which="morning", stop=True)
        self.assertIn("Morning message: not planned", self.ok("my_brief"))
        self.assertIn("can't find", self.refused("about_me", place="Boston, Peru"))

    def test_the_scheduled_run_reads_the_right_persons_brief(self):
        self.full()
        self.ok("plan", which="morning", at="07:30")
        with store.change() as db:
            db.execute("UPDATE kit_jobs SET next=?", (time.time() - 5,))
        (store.HOME / "data/agent.json").write_text(json.dumps({"id": "AGENT1234", "channel": "C"}))
        sent = []

        def catalex(*words, text=None, **_):
            if words[:2] == ("chats", "send"):
                self.assertIn("Call brief", text)
                with self.as_("ct_scheduled"):
                    self.ok("act_for", ticket=text.split("ticket ")[1].split("\n")[0])
                    answer = self.brief()
                    people._acting = None
                return {"events": [{"payload": {"kind": "message", "text": answer, "final": True}}]}
            sent.append(words)
            return {"id": "C", "status": "delivered"}
        with mock.patch.object(clock, "catalex", catalex):
            self.assertEqual(clock.tick_home(), [(1, "delivered")])
        self.assertEqual(sent[-1][sent[-1].index("--to") + 1], "ct_a")
        self.assertIn("Standup", sent[-1][sent[-1].index("--text") + 1])

    def test_google_is_only_for_the_owner(self):
        self.chain["google"] = {"refresh_token": "r"}
        asked = []

        def ask(method, url, query=None, body=None):
            asked.append(method)
            if url.endswith("/events"):
                return {"items": [{"summary": "Board", "start": {"dateTime": "2027-01-04T05:00:00Z"}, "end": {"dateTime": "2027-01-04T06:00:00Z"}}]}
            if url.endswith("/messages"):
                return {"messages": [{"id": "1"}, {"id": "2"}]}
            old = url.endswith("2")
            return {"internalDate": str(int((self.clock.timestamp() - (9 * 86400 if old else 60)) * 1000)), "payload": {"headers": [{"name": "From", "value": '"Bank" <a@bank.example>'}, {"name": "Subject", "value": "Old" if old else "Card <b>ending</b>"}]}}
        with mock.patch.object(google, "ask", ask):
            self.assertNotIn("Board", self.brief())
            self.assertEqual(asked, [])
            self.ok("confirm_owner", code=people.owner_code())
            text = self.brief()
            self.assertIn("10:30-11:30 Board", text)
            self.assertIn("IMPORTANT UNREAD EMAIL\nBank: Card ending", text)
            self.assertNotIn("Old", text)
            self.ok("switch", part="email", on=False)
            self.assertNotIn("Card", self.brief())
        self.assertEqual(set(asked), {"GET"})
        with mock.patch.object(google, "ask", mock.Mock(side_effect=mcp.Refused("Google's sign-in has ended."))):
            self.assertIn("Google calendar: Google's sign-in has ended", self.brief())

    def test_birthdays_on_29_february(self):
        self.ok("add_birthday", name="Leap", day="02-29")
        self.clock = datetime(2027, 2, 28, 7, tzinfo=KOLKATA)
        self.assertIn("Leap: today", self.brief())
        self.clock = datetime(2028, 2, 28, 7, tzinfo=KOLKATA)
        self.assertIn("Leap: tomorrow", self.brief())

    def test_bad_input(self):
        self.refused("plan", which="morning", at="7.30")
        self.refused("add_task", text="x", day="tomorrow")
        self.refused("add_birthday", name="x", day="13-40")
        self.refused("follow")
        self.assertIn("couldn't use that feed", self.refused("follow", feed="https://nothing.example/feed"))
        self.pages["https://page.example"] = "<html>hello"
        self.assertIn("doesn't give a calendar", self.refused("add_calendar", link="https://page.example"))
        self.assertIn("Ask first", self.refused("forget_me"))
        self.assertEqual(self.chain, {})


class FetchTest(unittest.TestCase):
    def test_only_public_secure_links(self):
        for host in ("127.0.0.1", "192.168.1.1", "169.254.169.254", "10.0.0.1", "::1"):
            with self.subTest(host), mock.patch.object(socket, "getaddrinfo", lambda *_, host=host, **__: [(0, 0, 0, "", (host, 443))]), self.assertRaisesRegex(mcp.Refused, "public internet"):
                sources.secure("https://cal.example/a.ics")
        for link in ("file:///etc/passwd", "ftp://x.example", "https://user:pass@x.example", "https://x.example:8443/", "https://", "https://x.example/a b"):
            with self.subTest(link), self.assertRaisesRegex(mcp.Refused, "normal web link"):
                sources.secure(link)

    def test_a_redirect_into_the_home_network_is_refused(self):
        where = {"out.example": "93.184.216.34", "inside.example": "192.168.0.1"}
        headers = Message()
        headers["Location"] = "https://inside.example/"
        opener = mock.Mock(open=mock.Mock(side_effect=urllib.error.HTTPError("u", 302, "Found", headers, None)))
        with mock.patch.object(socket, "getaddrinfo", lambda host, *_, **__: [(0, 0, 0, "", (where[host], 443))]), mock.patch("urllib.request.build_opener", return_value=opener), self.assertRaisesRegex(mcp.Refused, "public internet"):
            sources.fetch("webcal://out.example/a.ics")
        self.assertEqual(opener.open.call_count, 1)

    def test_feeds_of_both_kinds(self):
        now = datetime(2027, 1, 4, tzinfo=timezone.utc)
        rss = b"<rss><channel><item><title>A &amp;amp; B &lt;b&gt;bold&lt;/b&gt;</title><link>https://x.example/1</link><pubDate>Sun, 03 Jan 2027 10:00:00 GMT</pubDate></item><item><title>Old</title><link>https://x.example/2</link><pubDate>Fri, 01 Jan 2027 10:00:00 GMT</pubDate></item><item><title>Bad</title><link>javascript:alert(1)</link></item></channel></rss>"
        atom = b'<feed xmlns="http://www.w3.org/2005/Atom"><entry><title>C</title><link rel="self" href="https://x.example/self"/><link href="https://x.example/3"/><updated>2027-01-03T10:00:00Z</updated></entry></feed>'
        self.assertEqual([(s["title"], s["link"]) for d in (rss, atom) for s in sources.stories(d, now)], [("A & B bold", "https://x.example/1"), ("C", "https://x.example/3")])
        search = b"<rss xmlns:News='n'><channel><item><title>D</title><link>http://www.bing.com/news/apiclick.aspx?ref=x&amp;url=https%3a%2f%2fpaper.example%2fd&amp;c=1</link><description>What D is</description><News:Source>Paper</News:Source></item><item><title>E</title><link>http://www.bing.com/news/apiclick.aspx?url=javascript%3aalert(1)</link></item></channel></rss>"
        self.assertEqual(sources.stories(search, now), [{"title": "D", "link": "https://paper.example/d", "at": None, "from": "Paper", "gist": "What D is"}])
        for bad in (b'<!DOCTYPE x [<!ENTITY a "b">]><rss/>', b"not xml", b""):
            with self.assertRaisesRegex(mcp.Refused, "can't be read"):
                sources.stories(bad)


if __name__ == "__main__":
    unittest.main()
