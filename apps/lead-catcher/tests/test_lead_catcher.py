"""Lead Catcher: saving, scoring, telling the owner, follow-ups and stop."""
import csv
import json
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

APP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APP / "agent"), str(APP.parents[1])]
from kit import clock, mcp, people, store  # noqa: E402
import outbox  # noqa: E402
import server  # noqa: E402


CUSTOMER = [("welcome", {}), ("save_enquiry", {"need": "x"}), ("messages_allowed", {"allowed": False})]
RULES = [{"question": 1, "test": "at_least", "value": "50000", "points": 30}, {"question": 2, "test": "contains", "value": "Pune, Mumbai", "points": 20}]


class LeadTest(unittest.TestCase):
    """Each chat is a reference; "boss" is the owner."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        for patch in (mock.patch.object(store, "HOME", self.home), mock.patch.object(people, "_acting", None), mock.patch.object(outbox, "SHOWN", 0)):
            patch.start()
            self.addCleanup(patch.stop)
        store.setting("timezone", "Asia/Kolkata")
        (self.home / "data/agent.json").write_text(json.dumps({"id": "AGENT123456", "channel": "CH"}))
        self.ok("boss", "confirm_owner", code=people.owner_code())
        self.prepare()

    def call(self, ref, name, /, **arguments):
        with mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": ref}):
            return mcp.call(name, arguments)

    def ok(self, ref, name, /, **arguments):
        text, failed = self.call(ref, name, **arguments)
        self.assertFalse(failed, text)
        return text

    def no(self, ref, name, /, **arguments):
        text, failed = self.call(ref, name, **arguments)
        self.assertTrue(failed, text)
        self.assertNotIn("fault in the tool", text)
        return text

    def deliver(self, at=None, status="delivered"):
        """Run the clock with a fake CatalEx. Returns what went out as (chat, words)."""
        sent = []

        def fake(*words, **_):
            sent.append((words[words.index("--to") + 1], words[words.index("--text") + 1]))
            return {"status": status}
        with mock.patch.object(clock, "catalex", fake):
            clock.tick_home(at or time.time() + 1)
        return sent

    def test_only_the_owner_has_owner_tools(self):
        for name, (_, spec) in mcp.TOOLS.items():
            if not spec["description"].startswith("Owner only"):
                continue
            examples = {"integer": 1, "string": "x", "boolean": True, "array": [], "object": {}}
            arguments = {k: v.get("enum", [examples[v["type"]]])[-1] for k, v in spec["inputSchema"]["properties"].items()}
            with self.subTest(name):
                self.assertIn("Only the owner", self.no("ct_a", name, **arguments))

    def test_strangers_get_no_scheduler_and_no_chat_means_no_data(self):
        self.assertFalse({"remind", "schedule_work", "scheduled", "unschedule"} & set(mcp.TOOLS))
        for name in CUSTOMER:
            self.assertIn("can't tell which chat", self.no("", name[0], **name[1]))

    def prepare(self):
        self.ok("boss", "set_business", greeting="Hi from the studio", facts="We design kitchens in Pune.")
        self.ok("boss", "set_questions", questions=["What is your budget?", "Which city?"])
        self.ok("boss", "set_scoring", rules=RULES, good_at=50)

    def tomorrow(self, hour="10:00", days=1):
        return time.strftime("%Y-%m-%d", time.localtime(time.time() + days * 86400)) + "T" + hour

    def test_a_good_lead_is_told_once_and_scores_stay_private(self):
        first = self.ok("ct_a", "welcome")
        self.assertIn("Hi from the studio", first)
        self.assertIn("1. What is your budget?", first)
        self.assertIn("2. Which city?", self.ok("ct_a", "save_enquiry", need="new kitchen", name="Asha", contact="555-0100", question=1, answer="about 1.5 lakh"))
        self.assertEqual(self.deliver(), [])
        text = self.ok("ct_a", "save_enquiry", question=2, answer="pune")
        self.assertNotIn("50", text)
        told = self.deliver()
        self.assertEqual([r for r, _ in told], ["boss"])
        self.assertIn("score 50", told[0][1])
        self.ok("ct_a", "save_enquiry", question=2, answer="Mumbai")
        self.assertEqual(self.deliver(), [])
        self.assertNotIn("score", self.ok("ct_a", "welcome"))
        self.assertIn("nothing", self.ok("ct_b", "welcome"))

    def test_numbers_and_rules(self):
        for text, value in (("$20k", 20000), ("1,200 or so", 1200), ("1.5 lakh", 150000), ("2 people", 2), ("no idea", None)):
            self.assertEqual(server.number_in(text), value)
        self.assertFalse(server.fits({"test": "contains", "value": "pune"}, "Punejab"))
        for bad in ({"question": 9, "test": "answered", "points": 1}, {"question": 1, "test": "at_least", "value": "lots", "points": 1},
                    {"question": 1, "test": "magic", "value": "1", "points": 1}, {"question": 1, "test": "answered", "points": "5"}):
            self.no("boss", "set_scoring", rules=[bad], good_at=1)
        self.assertIn("1 scoring rules were dropped", self.ok("boss", "set_questions", questions=["What is your budget?"]))
        self.no("ct_a", "save_enquiry", question=5, answer="x")
        self.no("ct_a", "save_enquiry")

    def test_follow_up_needs_approval_and_stop_cancels_it(self):
        self.ok("ct_a", "save_enquiry", need="kitchen")
        shown = self.ok("boss", "draft_follow_up", number=1, text="Shall we visit?", when=self.tomorrow())
        self.assertIn("Reply stop", shown)
        self.assertEqual(store.rows("SELECT * FROM kit_jobs"), [])
        self.ok("boss", "approve", draft=1)
        self.assertIn("Shall we visit?", self.ok("boss", "lead", number=1))
        self.assertIn("at least a day", self.no("boss", "draft_follow_up", number=1, text="x", when=self.tomorrow("12:00")))
        self.ok("boss", "draft_follow_up", number=1, text="Second", when=self.tomorrow(days=3))
        self.ok("ct_a", "messages_allowed", allowed=False)
        self.assertIn("withdrawn", self.no("boss", "approve", draft=2))
        self.assertEqual(self.deliver(time.time() + 86400 * 1.5), [])
        self.assertIn("said stop", self.no("boss", "draft_follow_up", number=1, text="x", when=self.tomorrow()))
        self.assertIn("said stop", self.ok("boss", "leads"))

    def test_follow_up_hours_and_past(self):
        self.ok("ct_a", "save_enquiry", need="kitchen")
        for when in (self.tomorrow("22:00"), self.tomorrow("17:00"), "2020-01-01T10:00", "soon"):
            self.no("boss", "draft_follow_up", number=1, text="x", when=when)

    def test_a_stop_during_delivery_still_wins(self):
        self.ok("ct_a", "save_enquiry", need="kitchen")
        self.ok("boss", "draft_follow_up", number=1, text="Hello", when=self.tomorrow())
        self.ok("boss", "approve", draft=1)
        job = store.one("SELECT * FROM kit_jobs")
        agent = {"id": "AGENT123456", "channel": "CH"}
        with mock.patch.object(clock, "catalex", side_effect=RuntimeError("offline")):
            self.assertEqual(clock.run(agent, job, job["next"]), "retry")
        self.ok("ct_a", "messages_allowed", allowed=False)
        with mock.patch.object(clock, "catalex") as sender:  # the clock had already read the job
            self.assertEqual(clock.run(agent, job, job["next"]), "cancelled")
        sender.assert_not_called()

    def test_only_one_follow_up_waits_for_a_closed_window(self):
        self.ok("ct_a", "save_enquiry", need="kitchen")
        for days in (1, 3):
            self.ok("boss", "draft_follow_up", number=1, text=f"Day {days}", when=self.tomorrow(days=days))
            self.ok("boss", "approve", draft=1 if days == 1 else 2)
        due = [j["next"] for j in store.rows("SELECT * FROM kit_jobs ORDER BY next")]
        self.assertEqual(len(self.deliver(due[0], "held")), 1)
        self.assertEqual(self.deliver(due[1]), [])
        self.assertIn("skipped", self.ok("boss", "undelivered"))

    def test_export_is_a_safe_csv(self):
        self.ok("ct_a", "save_enquiry", need='=HYPERLINK("http://x")', name="-1+1|cmd", contact="+91 555 0100")
        file = Path(self.ok("boss", "export_leads").rsplit(" ", 1)[1])
        row = list(csv.reader(file.read_text(encoding="utf-8-sig").splitlines()))[1]
        self.assertEqual((row[2], row[3], row[4]), ("'-1+1|cmd", "+91 555 0100", '\'=HYPERLINK("http://x")'))


if __name__ == "__main__":
    unittest.main()
