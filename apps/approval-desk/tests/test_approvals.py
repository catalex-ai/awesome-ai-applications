"""Approval Desk: who may ask and decide, the rules, messages, the log, and Slack against a stand-in."""
import csv
import json
import os
import re
import sqlite3
import sys
import tempfile
import threading
import time
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "apps/approval-desk/agent")]
from kit import clock, mcp, people, slack, store, web  # noqa: E402
import book  # noqa: E402
import server  # noqa: E402,F401
import team_slack  # noqa: E402

MONDAY = next(d for n in range(1, 8) if (d := date(date.today().year + 1, 3, n)).weekday() == 0)


class Desk(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for patch in (mock.patch.object(store, "HOME", Path(folder.name)), mock.patch.object(people, "_acting", None), mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": "ct_owner"})):
            patch.start()
            self.addCleanup(patch.stop)
        store.setting("timezone", "Europe/London")
        with store.change() as db:
            db.execute("INSERT INTO kit_owner VALUES('ct_owner')")

    def as_(self, ref):
        return mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": ref})

    def ok(self, name, /, **arguments):
        text, failed = mcp.call(name, arguments)
        self.assertFalse(failed, text)
        return text

    def refused(self, name, /, **arguments):
        text, failed = mcp.call(name, arguments)
        self.assertTrue(failed, text)
        self.assertNotIn("fault in the tool", text)
        return text

    def join(self, name, sure=False, **more):
        code = re.search(r"[A-Z2-9]{4}-[A-Z2-9]{4}", self.ok("add_person", name=name, **more))[0]
        with self.as_(f"ct_{name.lower()}"):
            self.ok("use_code", code=code)
        if sure:
            self.ok("confirm_chat", name=name)

    def office(self):
        """Lee and Kim approve; Sam and Ana are in one team under Lee."""
        self.ok("message_wording", approve=book.wording_mark())
        self.ok("set_currency", currency="EUR")
        self.join("Lee"), self.join("Kim")
        self.join("Sam", team="Shop", approver="Lee"), self.join("Ana", team="Shop", approver="Lee")
        self.ok("set_kind", name="Leave", asks_for="dates", approver="Kim", most_days=10, notice_days=7, days_a_year=12)
        self.ok("set_kind", name="Expense", asks_for="amount", approver="Kim", most="2000", over="500", over_approver="Kim", receipt_over="50", firm=False)
        self.ok("confirm_chat", name="Lee"), self.ok("confirm_chat", name="Kim")

    def leave(self, who, first=0, last=2, send=True):
        with self.as_(f"ct_{who}"):
            text = self.ok("start_request", kind="leave", what="family visit", start=str(MONDAY + timedelta(days=first)), end=str(MONDAY + timedelta(days=last)))
            number = int(re.search(r"Request (\d+)", text)[1])
            if send:
                self.ok("send_request", number=number)
        return number

    def messages(self, who):
        return [r["body"] for r in store.rows("SELECT body FROM kit_jobs WHERE ref=? AND kind='text' AND days IS NULL ORDER BY id", f"ct_{who}")]


class DecisionTest(Desk):
    def test_a_request_from_start_to_end(self):
        self.office()
        with self.as_("ct_sam"):
            text = self.ok("start_request", kind="leave", what="family visit")
            self.assertIn("Ask for: the first day, the last day", text)
            self.assertIn("Still missing", self.refused("send_request", number=1))
            self.assertIn("Lee decides", self.ok("start_request", kind="Leave", request=1, start=str(MONDAY), end=str(MONDAY + timedelta(days=6))))
            self.assertIn("5 working days", self.ok("send_request", number=1))
            self.assertIn("already waiting", self.refused("send_request", number=1))
        self.assertIn('"family visit"', self.messages("lee")[0])
        self.assertIn("approve 1", self.messages("lee")[0])
        with self.as_("ct_lee"):
            self.assertIn("Sam: Leave", self.ok("waiting_for_me"))
            self.assertIn("Say why", self.refused("decide", number=1, decision="decline"))
            self.ok("decide", number=1, decision="decline", reason="stock count")
            self.assertIn("already declined", self.refused("decide", number=1, decision="approve"))
        self.assertIn('declined by Lee', self.messages("sam")[0])
        self.assertIn('"stock count"', self.messages("sam")[0])
        row = store.one("SELECT * FROM log WHERE request=1 AND did='declined'")
        self.assertEqual((row["who"], row["through"], row["details"]), ("Lee", "chat ct_lee", "stock count"))
        self.assertRegex(row["at"], r"^\d{4}-\d\d-\d\dT\d\d:\d\d:\d\d")

    def test_only_the_named_approver_can_decide(self):
        self.office()
        number = self.leave("sam")
        for ref in ("ct_sam", "ct_ana", "ct_kim", "ct_owner", "ct_stranger"):
            with self.as_(ref):
                self.refused("decide", number=number, decision="approve")
        self.assertEqual(store.one("SELECT state FROM requests")["state"], "waiting")

    def test_nobody_approves_their_own_request(self):
        self.office()
        self.assertIn("own", self.refused("add_person", name="Lee", approver="Lee"))
        with self.as_("ct_kim"):  # Kim would decide on her own large expense
            self.ok("start_request", kind="expense", what="chairs", amount="30")
            self.assertIn("own request", self.refused("send_request", number=1))
        self.ok("add_person", name="Kim", approver="Lee")
        with self.as_("ct_kim"):
            self.assertIn("went to Lee", self.ok("send_request", number=1))
        self.assertIn("own request", self.refused("hand_over", number=1, to="Kim"))
        with self.assertRaises(sqlite3.IntegrityError), store.change() as db:  # the database refuses it as well
            db.execute("UPDATE requests SET approver=person WHERE id=1")
        with self.assertRaises(mcp.Refused):
            book.route({"kind": "Expense", "person": book.person("Kim")["id"], "amount": 90000})

    def test_an_approver_chat_needs_the_owner_first(self):
        self.ok("message_wording", approve=book.wording_mark())
        self.join("Lee"), self.join("Sam", approver="Lee")
        self.ok("set_kind", name="Leave", asks_for="dates")
        with self.as_("ct_sam"):
            self.assertIn("isn't connected yet", self.ok("start_request", kind="Leave", what="x", start=str(MONDAY), end=str(MONDAY)))
        self.assertIn("NOT CONFIRMED", self.ok("list_people"))
        self.ok("confirm_chat", name="Lee")
        with self.as_("ct_sam"):
            self.ok("send_request", number=1)
        code = re.search(r"[A-Z2-9]{4}-[A-Z2-9]{4}", self.ok("new_code", name="Lee"))[0]
        with self.as_("ct_group"):  # a second chat starts unconfirmed too
            self.ok("use_code", code=code)
            self.assertIn("hasn't confirmed", self.refused("decide", number=1, decision="approve"))
        self.assertIn("Lee just linked a chat", self.messages("owner")[-1])

    def test_codes(self):
        self.join("Sam")
        code = re.search(r"[A-Z2-9]{4}-[A-Z2-9]{4}", self.ok("add_person", name="Ana"))[0]
        with self.as_("ct_sam"):
            self.assertIn("already belongs", self.refused("use_code", code=code))
        with self.as_("ct_x"):
            for _ in range(20):
                self.refused("use_code", code="AAAA-AAAA")
            self.assertIn("Too many", self.refused("use_code", code=code))
            self.assertIn("don't know who", self.refused("my_desk"))

    def test_two_answers_at_once_count_once(self):
        self.office()
        number, results = self.leave("sam"), []
        lee = book.person("Lee")

        def go(approve):
            try:
                results.append(book.decide(lee, "test", number, approve, "because"))
            except mcp.Refused:
                results.append(None)
        threads = [threading.Thread(target=go, args=(n % 2 == 0,)) for n in range(6)]
        [t.start() for t in threads], [t.join() for t in threads]
        self.assertEqual(sum(r is not None for r in results), 1)
        self.assertEqual(len(self.messages("sam")), 1)

    def test_requests_are_private(self):
        self.office()
        number = self.leave("sam", send=False)
        with self.as_("ct_ana"):
            self.assertIn("No requests yet", self.ok("my_desk"))
            for tool, arguments in (("send_request", {"number": number}), ("cancel_request", {"number": number}), ("start_request", {"kind": "Leave", "request": number}), ("all_requests", {}), ("show_log", {}),
                                    ("export_csv", {}), ("list_people", {}), ("confirm_chat", {"name": "Ana"}), ("add_person", {"name": "Bo"}), ("hand_over", {"number": number, "to": "Ana"}), ("read_slack", {}), ("message_wording", {})):
                self.refused(tool, **arguments)


class RuleTest(Desk):
    def test_firm_rules_stop_and_soft_rules_are_shown(self):
        self.office()
        with self.as_("ct_sam"):
            self.assertIn("at a time", self.ok("start_request", kind="Leave", what="x", start=str(MONDAY), end=str(MONDAY + timedelta(days=14))))
            self.assertIn("can't be sent", self.refused("send_request", number=1))
            soon = date.today() + timedelta(days=1 if date.today().weekday() < 4 else 3)
            self.assertIn("notice", self.ok("start_request", kind="Leave", what="x", start=str(soon), end=str(soon)))
            self.assertIn("approver will see", self.ok("start_request", kind="Expense", what="taxi", amount="80"))
            self.assertIn("went to Lee", self.ok("send_request", number=3))
            self.ok("start_request", kind="Expense", what="desk", amount="500.01", receipt="R-9")
            self.assertIn("went to Kim", self.ok("send_request", number=4))
        self.assertIn("Check: above EUR 50.00 it needs a receipt", self.messages("lee")[0])
        self.assertIn("Receipt: R-9", self.messages("kim")[0])

    def test_yearly_days_and_overlap(self):
        self.office()
        self.leave("sam", 0, 11)  # 10 working days of 12
        with self.as_("ct_sam"):
            start = MONDAY + timedelta(days=21)
            self.assertIn("13 of 12 days", self.ok("start_request", kind="Leave", what="x", start=str(start), end=str(start + timedelta(days=2))))

    def test_clashes_name_colleagues_only_to_the_approver(self):
        self.office()
        self.leave("sam", 0, 2)
        with self.as_("ct_ana"):
            text = self.ok("start_request", kind="Leave", what="wedding", start=str(MONDAY + timedelta(days=2)), end=str(MONDAY + timedelta(days=3)))
            self.assertIn("1 other in the team", text)
            self.assertNotIn("Sam", text)
            self.ok("send_request", number=2)
        self.assertIn("Also away: Sam", self.messages("lee")[1])
        with self.as_("ct_lee"):
            self.assertIn("Also away: Ana", self.ok("waiting_for_me"))

    def test_bad_input(self):
        self.office()
        with self.as_("ct_sam"):
            for more in (dict(kind="Holiday"), dict(kind="Leave", start="tomorrow"), dict(kind="Leave", start="2999-01-01"), dict(kind="Leave", amount="5"), dict(kind="Expense", amount="-5"), dict(kind="Expense", amount="1e9"),
                         dict(kind="Expense", start=str(MONDAY)), dict(kind="Leave", start=str(MONDAY), end=str(MONDAY - timedelta(days=1))), dict(kind="Leave", start=str(MONDAY + timedelta(days=5)), end=str(MONDAY + timedelta(days=6)))):
                self.refused("start_request", **more)
        self.refused("set_kind", name="Trip", asks_for="plain", most="5")
        self.refused("set_kind", name="Trip", asks_for="amount", over="5")

    def test_an_overlapping_or_repeated_request_is_refused(self):
        self.office()
        self.leave("sam", 0, 2)
        again = self.leave("sam", 1, 1, send=False)
        with self.as_("ct_sam"):
            self.assertIn("already have request 1", self.refused("send_request", number=again))


class MessageTest(Desk):
    def test_nothing_goes_out_before_the_wording_is_approved(self):
        self.office()
        store.setting("wording", "older")
        number = self.leave("sam", send=False)
        with self.as_("ct_sam"):
            self.assertIn("wording", self.refused("send_request", number=number))
        self.assertEqual(self.messages("lee"), [])
        self.refused("message_wording", approve="x")

    def test_a_slow_approver_is_reminded_until_nothing_waits(self):
        self.office()
        first, second = self.leave("sam", 0, 0), self.leave("ana", 7, 7)
        job = store.rows("SELECT * FROM kit_jobs WHERE days IS NOT NULL")
        self.assertEqual((len(job), job[0]["ref"], job[0]["at"]), (1, "ct_lee", "10:00"))
        self.assertGreaterEqual(job[0]["next"], time.time() + book.WAIT - 5)
        self.assertIn("Sam", job[0]["body"]), self.assertIn("Ana", job[0]["body"])
        with self.as_("ct_lee"):
            self.ok("decide", number=first, decision="approve")
        self.assertNotIn("Sam", store.one("SELECT body FROM kit_jobs WHERE days IS NOT NULL")["body"])
        with self.as_("ct_ana"):
            self.ok("cancel_request", number=second)
        self.assertIsNone(store.one("SELECT 1 FROM kit_jobs WHERE days IS NOT NULL"))
        self.assertIn("was cancelled", self.messages("lee")[-1])

    def test_handing_over(self):
        self.office()
        number = self.leave("sam")
        self.assertIn(f"someone else: {number}", self.ok("remove_person", name="Lee"))
        with self.as_("ct_lee"):
            self.refused("decide", number=number, decision="approve")
        self.ok("hand_over", number=number, to="Kim")
        with self.as_("ct_kim"):
            self.ok("decide", number=number, decision="approve")

    def test_sending_keeps_to_catalex_limits_and_failures_are_shown(self):
        self.office()
        with store.change() as db:
            for n in range(20):
                book.queue(db, 1, None, "chat", "ct_x", f"m{n}")
        at = [r["at"] for r in store.rows("SELECT at FROM outbox ORDER BY id")]
        self.assertLess(at[book.PER_HOUR - 1], time.time() + 1)
        self.assertGreater(at[book.PER_HOUR], time.time() + 3500)
        (store.HOME / "data/agent.json").write_text(json.dumps({"id": "AGENT123456", "channel": "C"}))
        with mock.patch.object(clock, "catalex", mock.Mock(side_effect=RuntimeError("CONTACT_UNKNOWN"))):
            for _ in range(clock.TRIES):
                clock.tick_home()
        self.assertIn("CONTACT_UNKNOWN", self.ok("all_requests"))


class LogTest(Desk):
    def test_the_log_cannot_be_changed_and_tampering_shows(self):
        self.office()
        self.leave("sam")
        for sql in ("UPDATE log SET who='x' WHERE id=1", "DELETE FROM log"):
            with self.assertRaisesRegex(sqlite3.IntegrityError, "cannot be changed"), store.change() as db:
                db.execute(sql)
        self.assertIn("intact", self.ok("show_log"))
        db = sqlite3.connect(store.HOME / "data/agent.db")  # someone with the file and no respect for triggers
        db.executescript("DROP TRIGGER log_stays; UPDATE log SET who='Someone' WHERE id=3")
        db.close()
        self.assertIn("line 3", self.ok("show_log"))

    def test_csv(self):
        self.office()
        with self.as_("ct_sam"):
            self.ok("start_request", kind="Expense", what="=HYPERLINK(\"x\")", amount="12.5")
            self.ok("send_request", number=1)
        folder = Path(re.search(r"Saved in (.+?):", self.ok("export_csv"))[1])
        with open(next(folder.glob("requests-*.csv")), encoding="utf-8-sig") as file:
            row = next(csv.DictReader(file))
        self.assertEqual((row["person"], row["amount"], row["what"][:2], row["approver"]), ("Sam", "12.50", "'=", "Lee"))
        with open(next(folder.glob("log-*.csv")), encoding="utf-8-sig") as file:
            self.assertEqual(list(csv.DictReader(file))[-1]["did"], "exported")


class SlackTest(Desk):
    """Ana (U1) asks, Lee (U2) decides, both on Slack."""

    def setUp(self):
        super().setUp()
        self.rooms, self.threads, self.sent, self.clock = {"D1": [], "D2": []}, {}, [], time.time() + 10

        def call(method, as_user=False, **fields):
            if method == "users.list":
                return {"members": [{"id": "U1", "name": "ana", "profile": {}}, {"id": "U2", "name": "lee", "profile": {}}]}
            if method == "conversations.open":
                return {"channel": {"id": fields["users"].replace("U", "D")}}
            if method == "chat.postMessage":
                if self.broken:
                    raise self.broken
                self.clock += 1
                ts = f"{self.clock:.6f}"
                self.sent.append((fields["channel"], fields["text"]))
                self.rooms[fields["channel"]].append({"user": "B", "bot_id": "B", "ts": ts, "text": fields["text"]})
                return {"channel": fields["channel"], "ts": ts}
            source = self.rooms[fields["channel"]] if method == "conversations.history" else self.threads.get(fields["ts"], [])
            return {"messages": [m for m in source if float(m["ts"]) > float(fields.get("oldest") or 0)]}
        self.broken = None
        patch = mock.patch.object(slack, "call", call)
        patch.start()
        self.addCleanup(patch.stop)
        self.ok("message_wording", approve=book.wording_mark())
        self.ok("add_person", name="Lee"), self.ok("add_person", name="Ana", approver="Lee")
        self.ok("set_kind", name="Leave", asks_for="dates")
        self.assertIn("ana: U1", self.ok("find_on_slack", name="AN"))
        self.ok("link_slack", name="Ana", account="U1"), self.ok("link_slack", name="Lee", account="U2")
        self.refused("link_slack", name="Lee", account="U1")

    def says(self, room, text, user=None, thread=None, **more):
        self.clock += 1
        message = {"user": user or room.replace("D", "U"), "ts": f"{self.clock:.6f}", "text": text, **more}
        (self.threads.setdefault(thread, []) if thread else self.rooms[room]).append(message)

    def test_a_request_by_slack_message(self):
        self.says("D1", "can I have leave? family visit"), self.says("D1", "x", bot_id="B"), self.says("D1", "joined", subtype="channel_join")
        text = self.ok("read_slack")
        self.assertIn("Message 1 from Ana: <<can I have leave", text)
        self.assertNotIn("joined", text)
        self.ok("slack_request", message=1, kind="Leave", what="family visit")
        self.assertIn("the first day, the last day", self.sent[-1][1])
        self.assertIn("No Slack messages", self.ok("read_slack"))
        self.says("D1", "Monday to Wednesday")
        self.assertIn("Unsent requests of theirs: 1", self.ok("read_slack"))
        self.ok("slack_request", message=2, kind="Leave", request=1, start=str(MONDAY), end=str(MONDAY + timedelta(days=2)))
        self.assertIn("send 1", self.sent[-1][1])
        self.assertEqual(store.one("SELECT state FROM requests")["state"], "draft")  # until she says so herself
        self.says("D2", "send 1"), self.ok("read_slack")
        self.assertIn("no request 1 of yours", self.sent[-1][1])
        self.says("D1", "Send 1."), self.ok("read_slack")
        asked = next((c, t) for c, t in self.sent if c == "D2" and "approve 1" in t)
        self.assertIn("family visit", asked[1])
        self.says("D1", "approve 1"), self.ok("read_slack")
        self.assertEqual(store.one("SELECT state FROM requests")["state"], "waiting")
        self.says("D2", "approve 1 but only two days")
        self.assertIn("from Lee: <<approve 1 but only two days>>", self.ok("read_slack"))
        self.assertEqual(store.one("SELECT state FROM requests")["state"], "waiting")
        self.ok("slack_other", message=store.one("SELECT max(id) n FROM slack_in")["n"])
        ts = store.one("SELECT ts FROM outbox WHERE text LIKE 'Request 1:%'")["ts"]
        self.says("D2", "someone else", user="U9", thread=ts)
        self.says("D2", "Approve", thread=ts), self.ok("read_slack")
        self.assertIn("approved by Lee", " ".join(t for c, t in self.sent if c == "D1"))
        self.assertEqual(store.one("SELECT through FROM log WHERE did='approved'")["through"], "Slack U2")
        count = len(self.sent)
        self.ok("read_slack")
        self.assertEqual(len(self.sent), count)

    def test_slack_reminders_failures_and_markup(self):
        with store.change() as db:
            book.queue(db, 1, None, "slack", "U1", "<!channel> & co")
        team_slack.send_waiting(), team_slack.send_waiting()
        self.assertEqual([t for _, t in self.sent], ["&lt;!channel&gt; &amp; co"])
        r = book.draft(book.person("Ana"), "t", "Leave", {"what": "x", "start": str(MONDAY), "end": str(MONDAY)}, {})
        book.send(book.person("Ana"), "t", r["id"])
        with store.change() as db:
            db.execute("UPDATE requests SET sent=sent-90000")
        with mock.patch.object(team_slack.time, "localtime", lambda *_: time.struct_time((2027, 1, 4, 10, 0, 0, 0, 4, 0))):
            self.ok("read_slack"), self.ok("read_slack")
        self.assertEqual(sum("Still waiting" in t for _, t in self.sent), 1)
        self.broken = web.Failed("no", 200)
        with store.change() as db:
            book.queue(db, 1, None, "slack", "U1", "lost")
        team_slack.send_waiting()
        self.assertIn("Slack refused it", self.ok("all_requests"))
        self.broken = web.Failed("no answer")
        with store.change() as db:
            book.queue(db, 1, None, "slack", "U1", "unsure")
        team_slack.send_waiting(), team_slack.send_waiting()
        self.assertIn("may or may not", self.ok("all_requests"))

    def test_the_hourly_check_is_planned_once(self):
        self.ok("watch_slack", first_hour=9, last_hour=11), self.ok("watch_slack", first_hour=9, last_hour=10)
        self.assertEqual([r["at"] for r in store.rows("SELECT at FROM kit_jobs WHERE kind='ask' ORDER BY at")], ["09:00", "10:00"])
        self.ok("watch_slack", stop=True)
        self.assertEqual(store.rows("SELECT * FROM kit_jobs WHERE kind='ask'"), [])


if __name__ == "__main__":
    unittest.main()
