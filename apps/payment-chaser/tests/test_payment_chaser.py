"""Payment Chaser: who sees a debt, when reminders go out, and what stops them."""
import json
import os
import sys
import tempfile
import time
import unittest
from datetime import timedelta
from pathlib import Path
from unittest import mock

APP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APP / "agent"), str(APP.parents[1])]
from kit import clock, mcp, people, store  # noqa: E402
import outbox  # noqa: E402
import server  # noqa: E402


CUSTOMER = [("my_invoices", {}), ("link_me", {"code": "x", "private": True}), ("say_paid", {"number": "A1"}), ("promise", {"number": "A1", "on": "2099-01-01"}),
            ("dispute", {"number": "A1", "reason": "x"}), ("messages_allowed", {"allowed": False})]


class ChaserTest(unittest.TestCase):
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
        self.ok("boss", "set_business", currency="Rs", payment="Bank transfer, reference is the invoice number")
        self.ok("boss", "add_invoice", customer="Asha Rao", number="A1", amount="1,250.10", due=self.ahead(-10), note="Shelves")
        self.link("ct_a", "Asha Rao")

    def ahead(self, days):
        return (server.today() + timedelta(days=days)).isoformat()

    def link(self, ref, name):
        code = self.ok("boss", "customer_code", customer=name).split(": ")[1][:9]
        self.ok(ref, "link_me", code=code.lower(), private=True)
        return code

    def plan(self, number="A1", **more):
        text = self.ok("boss", "plan_reminders", number=number, first=self.ahead(1), **more)
        self.ok("boss", "approve", draft=int(text.split()[1].strip(",")))
        return text

    def jobs(self):
        return store.rows("SELECT * FROM kit_jobs WHERE ref<>'boss' ORDER BY next")

    def test_a_debt_is_shown_only_to_its_owner(self):
        self.assertIn("Rs 1,250.10 left", self.ok("ct_a", "my_invoices"))
        other = self.ok("ct_b", "my_invoices")
        self.assertNotIn("Asha", other)
        missing = self.no("ct_b", "say_paid", number="Z9").replace("Z9", "A1")
        for name, arguments in (("say_paid", {}), ("dispute", {"reason": "x"}), ("promise", {"on": self.ahead(2)})):
            self.assertEqual(self.no("ct_b", name, number="A1", **arguments), missing)
        self.assertEqual(store.one("SELECT state FROM invoices")["state"], "open")

    def test_codes_work_once_in_private_and_cannot_be_guessed(self):
        self.ok("boss", "add_invoice", customer="Ben", number="B1", amount="5", due=self.ahead(1))
        code = self.ok("boss", "customer_code", customer="ben").split(": ")[1][:9]
        self.assertIn("private chat", self.no("ct_b", "link_me", code=code, private=False))
        self.ok("ct_b", "link_me", code=code, private=True)
        self.no("ct_c", "link_me", code=code, private=True)
        for _ in range(4):
            self.no("ct_c", "link_me", code="", private=True)
        code = self.ok("boss", "customer_code", customer="Ben").split(": ")[1][:9]
        self.assertIn("Too many", self.no("ct_c", "link_me", code=code, private=True))
        self.assertIn("No invoice is connected", self.ok("ct_b", "my_invoices"))  # the new code cut the old chat off

    def test_reminders_get_firmer_and_go_to_the_right_chat(self):
        shown = self.plan()
        self.assertIn("friendly reminder that invoice A1 for Rs 1,250.10", shown)
        self.assertIn("How to pay: Bank transfer", shown)
        self.deliver()
        out = [self.deliver(j["next"] + 1) for j in self.jobs()]
        self.assertEqual([[ref for ref, _ in some] for some in out], [["ct_a"]] * 4)
        self.assertIn("last automatic reminder", out[3][0][1])
        self.assertTrue(all(server.LAST in some[0][1] for some in out))
        self.assertIn("Only 0 of 4", self.no("boss", "plan_reminders", number="A1", first=self.ahead(60)))

    def test_nothing_is_planned_without_approval_or_a_connected_person(self):
        self.ok("boss", "plan_reminders", number="A1")
        self.assertEqual(self.jobs(), [])
        self.ok("boss", "add_invoice", customer="Ben", number="B1", amount="5", due=self.ahead(-5))
        self.assertIn("hasn't connected", self.no("boss", "plan_reminders", number="B1"))

    def test_paid_disputed_and_stop_end_reminders_at_once(self):
        for name, arguments, state in (("say_paid", {"number": "a1", "how": "by bank today"}, "says paid"), ("dispute", {"number": "A1", "reason": "Wrong shelf"}, "disputed")):
            self.plan()
            self.assertEqual(len(self.jobs()), 4)
            self.deliver()
            self.ok("ct_a", name, **arguments)
            self.assertEqual(self.jobs(), [])
            self.assertEqual([r for r, _ in self.deliver()], ["boss"])
            self.assertIn(state, self.ok("boss", "owed"))
            self.assertIn(state, self.no("boss", "plan_reminders", number="A1"))
            self.ok("boss", "reopen", number="A1")
        self.plan()
        self.ok("ct_a", "messages_allowed", allowed=False)
        self.assertEqual(self.jobs(), [])
        self.assertIn("no messages", self.no("boss", "plan_reminders", number="A1"))
        self.ok("ct_a", "messages_allowed", allowed=True)
        self.plan()

    def test_paid_after_a_draft_blocks_its_approval(self):
        self.ok("boss", "plan_reminders", number="A1")
        self.ok("boss", "record_payment", number="A1", amount="250.10")
        self.assertIn("withdrawn", self.no("boss", "approve", draft=1))
        self.assertIn("Rs 1,000.00", self.ok("boss", "plan_reminders", number="A1"))
        self.assertIn("Only Rs 1,000.00 is open", self.no("boss", "record_payment", number="A1", amount="1000.01"))
        self.assertIn("paid in full", self.ok("boss", "record_payment", number="A1", amount="1000"))
        self.assertEqual(self.ok("boss", "owed"), "Nobody owes you anything.")
        self.assertIn("already paid", self.no("ct_a", "say_paid", number="A1"))

    def test_customers_cannot_settle_an_invoice(self):
        self.ok("ct_a", "say_paid", number="A1", part="50")
        self.assertIn("Owed: Rs 1,250.10", self.ok("boss", "owed"))
        self.assertIn("paid Rs 50.00", self.ok("boss", "owed"))
        self.no("ct_a", "record_payment", number="A1", amount="1250.10")

    def test_a_promise_pauses_until_after_that_day(self):
        self.plan(every_days=3)
        self.ok("ct_a", "promise", number="A1", on=self.ahead(5))
        self.assertEqual(len(self.jobs()), 2)  # days 7 and 10 stay, 1 and 4 go
        self.assertIn(f"promised for {self.ahead(5)}", self.ok("boss", "owed"))
        for bad in (self.ahead(-1), self.ahead(60), "next week"):
            self.no("ct_a", "promise", number="A1", on=bad)
        self.assertIn("promised", self.no("boss", "plan_reminders", number="A1", first=self.ahead(4)))
        self.ok("boss", "record_payment", number="A1", amount="50")  # a part payment doesn't undo the promise for the rest
        self.assertIn(f"promised for {self.ahead(5)}", self.ok("boss", "owed"))

    def test_limits_on_hours_frequency_and_words(self):
        for bad in ({"at": "08:59"}, {"at": "17:00"}, {"at": "9"}, {"every_days": 2}, {"first": self.ahead(-1)}, {"words": ["x"] * 5},
                    {"words": ["Pay or we go to court"]}, {"words": ["We will tell your boss"]}, {"words": [" "]}):
            with self.subTest(bad):
                self.no("boss", "plan_reminders", number="A1", **bad)
        self.plan()
        self.ok("boss", "add_invoice", customer="asha rao", number="A2", amount="9", due=self.ahead(-3))
        self.assertIn("already gets a reminder", self.no("boss", "plan_reminders", number="A2", first=self.ahead(2)))
        self.ok("boss", "plan_reminders", number="A2", first=self.ahead(4), words=["Please have a look at A2."])

    def test_two_drafts_for_one_person_keep_the_gap(self):
        self.ok("boss", "add_invoice", customer="Asha Rao", number="A2", amount="9", due=self.ahead(-3))
        self.assertIn("has connected", self.ok("boss", "plan_reminders", number="A1", first=self.ahead(1), words=["One"]))
        self.assertIn("Draft 1 already has", self.no("boss", "plan_reminders", number="A2", first=self.ahead(3), words=["Two"]))
        self.ok("boss", "plan_reminders", number="A2", first=self.ahead(4), words=["Two"])
        self.ok("boss", "approve", draft=1)
        self.ok("boss", "approve", draft=2)

    def test_only_one_reminder_waits_for_a_closed_window(self):
        self.plan()
        first, second, third = [j["next"] for j in self.jobs()][:3]
        self.assertEqual(len([s for s in self.deliver(first + 1, "held") if s[0] == "ct_a"]), 1)
        self.assertEqual(self.deliver(second + 1), [])
        with mock.patch.object(outbox.time, "time", lambda: second + 60):
            self.ok("ct_a", "my_invoices")  # they wrote, so the window is open again
        self.assertEqual(len(self.deliver(third + 1)), 1)

    def test_csv_all_or_nothing(self):
        good = f"customer,number,amount,due\nBen,B1,10.50,{self.ahead(3)}\nBen,B2,1,{self.ahead(4)}\n"
        for bad in (good + "Cy,B3,ten,2027-01-01", good + "Cy,A1,1,2027-01-01", good + "Cy,B3,1,1/2/27", good + ",B3,1,2027-01-01", good + "Cy,B3,0,2027-01-01", "customer,amount\nBen,1"):
            self.no("boss", "load_invoices", csv_text=bad)
        self.assertEqual(store.one("SELECT count(*) AS n FROM invoices")["n"], 1)
        self.assertIn("Added 2", self.ok("boss", "load_invoices", csv_text=good))
        self.no("boss", "load_invoices", csv_text=good)


if __name__ == "__main__":
    unittest.main()
