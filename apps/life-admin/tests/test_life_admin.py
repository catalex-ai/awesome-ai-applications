"""Life Admin: long numbers never reach the disk, nothing read from a photo counts until checked, and dates are right."""
import base64
import importlib.util
import json
import os
import sys
import tempfile
import time
import unittest
from datetime import date, datetime, timedelta
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

APP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APP.parents[1]), str(APP / "agent")]
from kit import clock, mcp, people, store  # noqa: E402

spec = importlib.util.spec_from_file_location("life_admin", APP / "agent/server.py")
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)


time_now = server.time.time


def small_pdf(words):
    page = f"BT /F1 16 Tf 60 700 Td ({words}) Tj ET"
    parts = ["<</Type/Catalog/Pages 2 0 R>>", "<</Type/Pages/Kids[3 0 R]/Count 1>>", "<</Type/Page/Parent 2 0 R/MediaBox[0 0 595 842]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
             f"<</Length {len(page)}>>stream\n{page}\nendstream", "<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
    out, starts = "%PDF-1.4\n", []
    for n, part in enumerate(parts, 1):
        starts.append(len(out))
        out += f"{n} 0 obj{part}endobj\n"
    table = "".join(f"{at:010} 00000 n \n" for at in starts)
    return f"{out}xref\n0 6\n0000000000 65535 f \n{table}trailer<</Size 6/Root 1 0 R>>\nstartxref\n{len(out)}\n%%EOF\n".encode()


class LifeAdminTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.now(2027, 1, 5)
        for patch in (mock.patch.object(store, "HOME", Path(folder.name)), mock.patch.object(people, "_acting", None), mock.patch.object(server, "today", lambda: self.at.date()),
                      mock.patch.object(server.time, "time", lambda: self.at.timestamp()), mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": "ct_a"})):
            patch.start()
            self.addCleanup(patch.stop)
        store.setting("timezone", "Asia/Kolkata")

    def now(self, *parts):
        self.at = datetime(*parts, 12, tzinfo=ZoneInfo("Asia/Kolkata"))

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

    def save(self, title="Passport", kind="document", from_file=False, **more):
        return self.ok("save_thing", kind=kind, title=title, from_file=from_file, **more)

    def jobs(self):
        return [(datetime.fromtimestamp(j["next"], ZoneInfo(j["zone"])).strftime("%Y-%m-%d %H:%M"), j["body"]) for j in store.rows("SELECT * FROM kit_jobs ORDER BY next")]

    def test_long_numbers_are_cut_and_never_stored(self):
        self.save(title="Passport Z1234567", whose="Maya 9876543210", due="2031-05-03", number_ending="Z1234567", notes="card 4111 1111 1111 1111, PAN ABCDE1234F, issued 2021-05-04")
        self.ok("change_thing", number=1, notes="file 555-66-7788 and GB29NWBK60161331926819, from 04/05/2021", number_ending="Z7654321")
        self.ok("remind", text="call about 123456789012", when="2028-01-01T09:00")
        self.ok("schedule_work", request="check policy AB99887766", at="09:00", days="sun")
        text = self.ok("things") + self.ok("scheduled")
        self.assertIn("number ending 4321", text)
        self.assertIn("from 04/05/2021", text)
        for file in (store.HOME / "data").iterdir():
            data = file.read_bytes()
            for secret in (b"1234567", b"7654321", b"9876543210", b"4111 1111", b"ABCDE1234F", b"555-66", b"GB29NWBK", b"123456789012", b"AB99887766"):
                self.assertNotIn(secret, data, file.name)

    def test_ordinary_text_is_left_alone(self):
        for text in ("Golf 2019, AB12 CDE", "Golf2019", "tyres 205/55 R16", "2020-01-05 to 2030-01-05", "05/01/2027", "policy year 2026-27", "Flat 12B, 3rd floor", "iPhone 15", "Windows 11 Pro 2025"):
            self.assertEqual(server.clean(text), text)

    def test_what_a_photo_said_waits_for_the_person(self):
        text = self.save(from_file=True, due="2031-05-03")
        self.assertIn("Not confirmed yet", text)
        self.assertEqual(self.jobs(), [])
        self.assertIn("NOT CHECKED BY THE PERSON", self.ok("things", search="passport"))
        self.ok("change_thing", number=1, due="2031-03-05")
        self.assertEqual(self.jobs(), [])
        self.refused("done", number=1)
        self.assertIn("expires Wed 2031-03-05", self.ok("confirm_thing", number=1))
        self.assertEqual([j[0] for j in self.jobs()], ["2030-06-08 09:00", "2030-12-05 09:00", "2031-02-03 09:00", "2031-03-12 09:00"])
        self.assertEqual(self.jobs()[1][1], "Reminder: Passport expires in 90 days, on Wed 5 Mar 2031.")
        self.assertIn("needs from_file", self.refused("save_thing", kind="document", title="x"))

    def test_reminders_that_are_still_to_come(self):
        self.save(title="Car insurance", kind="insurance", due="2027-01-20", every_months=12, cost="12000", currency="inr")
        self.assertEqual(self.jobs(), [("2027-01-13 09:00", "Reminder: Car insurance runs out in 7 days, on Wed 20 Jan 2027. It costs 12000.00 INR."),
                                       ("2027-01-27 09:00", "Reminder: Car insurance was due on Wed 20 Jan 2027. Done? Tell me and I'll set the next one.")])
        self.assertIn("Past its date", self.save(title="Old", due="2026-12-01") and self.ok("coming_up"))
        self.assertIn("35 days ago", self.ok("coming_up"))

    def test_subscriptions_move_on_by_themselves(self):
        self.save(title="Cloud storage", kind="subscription", due="2026-01-31", every_months=1, renews_itself=True, cost="130", currency="INR")
        self.assertEqual(self.jobs(), [])  # monthly ones don't nag
        self.assertIn("renews Sun 2027-01-31", self.ok("things"))
        self.now(2027, 2, 10)
        self.assertIn("renews Sun 2027-02-28", self.ok("things"))
        self.now(2027, 3, 5)
        self.assertIn("renews Wed 2027-03-31", self.ok("things"))
        self.save(title="Domain", kind="subscription", due="2027-06-01", every_months=12, renews_itself=True)
        self.assertEqual([j[0][:10] for j in self.jobs()], ["2027-05-25", "2027-05-31", "2028-05-25", "2028-05-31", "2029-05-25", "2029-05-31"])

    def test_done_sets_the_next_date(self):
        self.save(title="Boiler service", kind="home", due="2027-01-10", every_months=12)
        self.assertIn("is due Thu 2028-01-20", self.ok("done", number=1, on="2027-01-20"))  # upkeep counts from the day it was done
        self.save(title="Car insurance", kind="insurance", due="2027-02-10", every_months=12, cost="100", currency="USD")
        self.assertIn("runs out Thu 2028-02-10,", self.ok("done", number=2, cost="110"))  # a renewal from the old date
        self.save(title="Visa", due="2027-02-10")
        self.assertIn("When does the new one", self.refused("done", number=3))
        self.assertIn("isn't after", self.refused("done", number=3, next_due="2026-01-01"))
        self.ok("done", number=3, next_due="2030-02-10")
        self.assertFalse([j for j in self.jobs() if j[0] < "2027-12" and "Visa" in j[1]])

    def test_yearly_costs_are_exact(self):
        for title, cost, currency, every in (("Music", "9.99", "USD", 1), ("Phone", "0.10", "USD", 1), ("Insurance", "1,200", "INR", 12), ("Filter", "50", "", 4), ("Passport", "36", "USD", 0)):
            self.save(title=title, kind="other", cost=cost, currency=currency, every_months=every, due="2027-03-01")
        self.save(title="Letter", kind="other", cost="999", currency="INR", every_months=12, from_file=True)
        text = self.ok("yearly_costs")
        self.assertIn("Not counted until the person confirms them: Letter", text)
        self.assertIn("USD: 121.08 a year, 10.09 a month", text)
        self.assertIn("INR: 1350.00 a year", text)  # 50 took the last currency used
        self.assertIn("Once only, not in the total:\n- Passport: 36.00 USD", text)

    def test_people_are_apart(self):
        self.save(due="2031-05-03")
        with self.as_("ct_b"):
            self.assertIn("Nothing is saved yet", self.ok("things"))
            self.assertIn("No costs", self.ok("yearly_costs"))
            for name, more in (("confirm_thing", {"number": 1}), ("change_thing", {"number": 1, "title": "x"}), ("done", {"number": 1}), ("forget_things", {"numbers": [1]})):
                self.assertIn("no 1 in this chat", self.refused(name, **more))
            self.ok("confirm_owner", code=people.owner_code())
            self.assertIn("Nothing is saved yet", self.ok("things"))
        self.assertIn("Passport", self.ok("things"))

    def test_forgetting_leaves_nothing(self):
        self.save(title="Gym contract", due="2027-06-01")
        self.ok("forget_things", numbers=[1])
        self.assertEqual(self.jobs(), [])
        for file in (store.HOME / "data").iterdir():
            self.assertNotIn(b"Gym", file.read_bytes())

    def test_changing_twice_leaves_one_set_of_reminders(self):
        self.save(title="Warranty", kind="warranty", due="2027-06-01")
        for due in ("2027-07-01", "2027-08-01", "2027-08-01"):
            self.ok("change_thing", number=1, due=due)
        self.assertEqual([j[0][:10] for j in self.jobs()], ["2027-07-02", "2027-08-08"])
        self.ok("change_thing", number=1, remind_days_before=[10])
        self.assertEqual([j[0][:10] for j in self.jobs()], ["2027-07-22", "2027-08-08"])
        self.assertIn("already saved", self.refused("save_thing", kind="warranty", title="warranty", from_file=False))

    def test_a_sent_reminders_number_used_again_is_left_alone(self):
        self.save(title="Warranty", kind="warranty", due="2027-06-01")
        with store.change() as db:
            db.execute("DELETE FROM kit_jobs")
        self.at += timedelta(seconds=5)
        with mock.patch.object(clock.time, "time", lambda: self.at.timestamp()):
            self.ok("remind", text="call mum", when="2028-01-01T09:00")
        self.ok("forget_things", numbers=[1])
        self.assertEqual([j[1] for j in self.jobs()], ["call mum"])

    def test_more_things_than_the_kit_allows_reminders_and_the_right_chat_gets_them(self):
        for n in range(15):
            self.save(title=f"Paper {chr(65 + n)}", due="2029-01-01")
        self.assertEqual(len(self.jobs()), 60)
        self.ok("remind", text="x", at="09:00")
        with store.change() as db:
            db.execute("DELETE FROM kit_jobs WHERE id>1")
            db.execute("UPDATE kit_jobs SET next=?", (self.at.timestamp() - 5,))
        (store.HOME / "data/agent.json").write_text(json.dumps({"id": "AGENT1234", "channel": "C"}))
        with mock.patch.object(clock, "catalex", mock.Mock(return_value={"status": "delivered"})) as sent:
            self.assertEqual(clock.tick_home(self.at.timestamp()), [(1, "delivered")])
        words = sent.call_args[0]
        self.assertEqual(words[words.index("--to") + 1], "ct_a")
        self.assertIn("Paper A expires in 270 days", words[words.index("--text") + 1])

    def attach(self, name, data):
        file = store.HOME / ".relay/attachments/7f3a" / name
        file.parent.mkdir(parents=True, exist_ok=True)
        file.write_bytes(data)
        return f".relay/attachments/7f3a/{name}"

    def open_file(self, path):
        return mcp.answer({"method": "tools/call", "params": {"name": "open_file", "arguments": {"path": path}}}, "t")

    def test_an_attachment_opens_only_in_the_chat_it_came_to(self):
        path = self.attach("letter.pdf", small_pdf("Cover ends 2027-04-03"))
        with mock.patch.object(server.time, "time", time_now):
            got = self.open_file(path)
            self.assertIn("Cover ends 2027-04-03", got["content"][0]["text"])
            self.assertEqual(got["content"][1]["mimeType"], "image/png")
            with self.as_("ct_b"):
                self.assertEqual(self.open_file(path), {"content": [{"type": "text", "text": "There is no such attachment in this chat."}], "isError": True})
            picture = self.attach("photo.png", base64.b64decode(got["content"][1]["data"]))
            got = self.open_file(picture)
            self.assertEqual((got["isError"], got["content"][1]["mimeType"], len(got["content"])), (False, "image/jpeg", 2))

    def test_nothing_else_can_be_opened(self):
        self.save()
        (store.HOME / ".relay/attachments").mkdir(parents=True)
        (store.HOME / ".relay/attachments/link.pdf").symlink_to(store.HOME / "data/agent.db")
        for path in ("data/agent.db", ".relay/attachments/../../data/agent.db", "/etc/hosts", ".relay/attachments", ".relay/attachments/link.pdf", ".relay/attachments/none.pdf", ""):
            self.assertIn("no such attachment", self.refused("open_file", path=path))
        self.assertIn("can't open that PDF", self.refused("open_file", path=self.attach("bad.pdf", b"nope")))
        self.assertIn("photos and PDFs only", self.refused("open_file", path=self.attach("run.sh", b"echo")))

    def test_months(self):
        self.assertEqual([server.months_on(date(2027, 1, 31), n) for n in (1, 11, 12, 13)], [date(2027, 2, 28), date(2027, 12, 31), date(2028, 1, 31), date(2028, 2, 29)])

    def test_bad_input(self):
        for bad in ({"due": "05/01/2027"}, {"due": "0207-01-01"}, {"cost": "lots"}, {"cost": "5"}, {"cost": "-5", "currency": "INR"}, {"every_months": -1}, {"renews_itself": True}, {"notes": "x" * 400}, {"remind_days_before": [9999]}, {"title": " "}):
            self.refused("save_thing", **{"kind": "other", "title": "x", "from_file": False, **bad})
        self.assertIn("Nothing is saved", self.ok("things"))


if __name__ == "__main__":
    unittest.main()
