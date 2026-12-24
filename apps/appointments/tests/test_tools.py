import json
import os
import subprocess
import sys
from pathlib import Path

from appointments.tools import CUSTOMER, OWNER, Session
from tests.base import Case

APP = Path(__file__).resolve().parents[1]
DETAILS = json.dumps({"short_name": "Asha", "phone": "+15550100001"})


class SessionTests(Case):
    def session(self, role="customer", person="ct_asha", details=DETAILS):
        return Session(role, person, details, self.desk)

    def test_the_two_lists_never_mix(self):
        self.assertEqual(set(CUSTOMER) & set(OWNER), set())
        for name in OWNER:
            self.assertFalse(self.session().call(name, {})["done"], name)
        for name in CUSTOMER:
            self.assertFalse(Session("owner", desk=self.desk).call(name, {})["done"], name)

    def test_without_a_person_every_call_is_refused(self):
        for person in (None, ""):
            for name in CUSTOMER:
                result = self.session(person=person).call(name, {k: "2027-01-05" for k in CUSTOMER[name]["inputSchema"]["required"]})
                self.assertFalse(result["done"], name)
        self.assertIsNone(self.read("customers.json"))

    def test_no_tool_takes_an_identity(self):
        for spec in CUSTOMER.values():
            self.assertFalse({"customer_id", "person", "phone", "customer"} & set(spec["inputSchema"]["properties"]))
        self.assertIn("unknown", self.session().call("my_bookings", {"person": "ct_ben"})["reason"])

    def test_the_whatsapp_number_is_saved_with_the_booking(self):
        s = self.session()
        s.call("set_my_name", {"name": "Asha"})
        offer = s.call("prepare_booking", {"start": "2027-01-05T10:00"})
        self.assertTrue(s.call("confirm", {"proposal_id": offer["proposal_id"]})["done"])
        self.assertEqual(next(iter(self.read("bookings.json").values()))["phone"], "+15550100001")

    def test_broken_details_do_not_break_the_chat(self):
        for details in ("not json", "[]", '{"phone": 5}', '{"phone": "x"}', None):
            self.assertIn("name", self.session(person="ct_x", details=details).call("get_business_info", {}))

    def test_news_comes_with_the_first_answer_only(self):
        self.desk.create("Asha", "2027-01-05T10:00", phone="+15550100001")
        s = self.session()
        self.assertEqual(s.call("get_business_info", {})["tell_customer_first"], ["You have a new appointment on Tuesday 5 January at 10:00 am."])
        self.assertNotIn("tell_customer_first", s.call("my_bookings", {}))

    def test_bad_arguments_are_explained(self):
        owner = Session("owner", desk=self.desk)
        for name, arguments in [("create_booking", {"name": "A"}), ("create_booking", {"name": 5, "start": "x"}), ("cancel_bookings", {"booking_ids": [1]}),
                                ("move_bookings", {"moves": [{"booking_id": "b1"}]}), ("create_booking", {"name": "A", "start": "tomorrow"}),
                                ("change_settings", {"changes": {"colour": "red"}}), ("cancel_bookings", {"booking_ids": ["b-none"]})]:
            result = owner.call(name, arguments)
            self.assertFalse(result["done"], name)
            self.assertTrue(result["reason"])

    def test_the_owner_hears_when_nobody_can_be_told(self):
        booking = self.book(self.customer(), "2027-01-05T10:00")
        result = Session("owner", desk=self.desk).call("cancel_bookings", {"booking_ids": [booking]})
        self.assertIn("appointments start", result["warning"])


class ServerTests(Case):
    def ask(self, *flags, messages):
        done = subprocess.run([sys.executable, str(APP / "server.py"), *flags], input="\n".join(json.dumps(m) for m in messages) + "\nnot json\n",
                              capture_output=True, text=True, env=os.environ, timeout=30, cwd=self.home)
        self.assertEqual(done.returncode, 0, done.stderr)
        return [json.loads(line) for line in done.stdout.splitlines()]

    def test_a_whole_conversation_over_stdio(self):
        call = lambda i, name, **a: {"jsonrpc": "2.0", "id": i, "method": "tools/call", "params": {"name": name, "arguments": a}}
        replies = self.ask("--role", "customer", "--person", "ct_asha", "--person-details", DETAILS, messages=[
            {"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}, {"jsonrpc": "2.0", "method": "notifications/initialized"},
            {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}, call(3, "get_my_name"), {"jsonrpc": "2.0", "id": 4, "method": "nope"}])
        self.assertEqual([r["id"] for r in replies], [1, 2, 3, 4])
        self.assertEqual({t["name"] for t in replies[1]["result"]["tools"]}, set(CUSTOMER))
        self.assertIn("Asha", replies[2]["result"]["content"][0]["text"])
        self.assertIn("error", replies[3])
