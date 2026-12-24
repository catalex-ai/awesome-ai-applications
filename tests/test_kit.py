"""The shared kit: tool server, chat identity, scheduler."""
import io
import json
import os
import sys
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock
from zoneinfo import ZoneInfo

sys.path.insert(0, str(Path(__file__).resolve().parents[1]))
from kit import clock, google, keys, library, mcp, people, slack, store, web  # noqa: E402

AGENT = {"id": "AGENT123456", "channel": "CH"}


class KitTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for patch in (mock.patch.object(store, "HOME", Path(folder.name)), mock.patch.object(people, "_acting", None),
                      mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": "ct_a"})):
            patch.start()
            self.addCleanup(patch.stop)
        store.setting("timezone", "Asia/Kolkata")

    def as_(self, ref):
        return mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": ref})

    def ok(self, name, **arguments):
        text, failed = mcp.call(name, arguments)
        self.assertFalse(failed, text)
        return text

    def refused(self, name, **arguments):
        text, failed = mcp.call(name, arguments)
        self.assertTrue(failed, text)
        return text


class ServerTest(KitTest):
    def test_protocol(self):
        out = io.StringIO()
        asks = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {"protocolVersion": "2025-06-18"}},
                {"jsonrpc": "2.0", "method": "notifications/initialized"}, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"},
                {"jsonrpc": "2.0", "id": 3, "method": "tools/call", "params": {"name": "time_now", "arguments": {}}},
                {"jsonrpc": "2.0", "id": 4, "method": "nope"}]
        mcp.serve("t", io.StringIO("not json\n[]\n" + "\n".join(map(json.dumps, asks))), out)
        replies = [json.loads(x) for x in out.getvalue().splitlines()]
        self.assertEqual([r["id"] for r in replies], [1, 2, 3, 4])
        remind = next(t for t in replies[1]["result"]["tools"] if t["name"] == "remind")
        self.assertEqual(remind["inputSchema"]["required"], ["text"])
        self.assertIn("Asia/Kolkata", replies[2]["result"]["content"][0]["text"])
        self.assertIn("error", replies[3])

    def test_bad_calls_are_explained(self):
        self.assertIn("needs text", self.refused("remind"))
        self.assertIn("number should be", self.refused("unschedule", number="1"))
        self.assertIn("no argument", self.refused("remind", text="x", who="y"))
        self.assertIn("no tool", self.refused("rm"))


class PeopleTest(KitTest):
    def test_no_identity_means_no_data(self):
        for bad in ("", "../x", "a b"):
            with self.as_(bad):
                self.assertIn("can't tell which chat", self.refused("scheduled"))

    def test_owner_code_works_once_and_for_one_chat(self):
        code = people.owner_code()
        self.assertFalse(people.is_owner())
        self.ok("confirm_owner", code=f"my code is {code}")
        self.assertTrue(people.is_owner())
        with self.as_("ct_b"):
            self.assertFalse(people.is_owner())
            self.refused("confirm_owner", code=code)
        self.assertNotEqual(people.owner_code(), code)

    def test_a_wrong_code_before_setup_is_refused_quickly(self):
        start = time.time()
        self.assertIn("isn't the owner code", self.refused("confirm_owner", code="1"))
        self.assertLess(time.time() - start, 2)

    def test_guessing_is_stopped(self):
        good = people.owner_code()
        for _ in range(people.OWNER_TRIES):
            self.refused("confirm_owner", code="x")
        self.assertIn("Too many", self.refused("confirm_owner", code=good))


class ClockTest(KitTest):
    def test_days_and_daylight_saving(self):
        self.assertEqual(clock.day_set("mon-fri"), [0, 1, 2, 3, 4])
        self.assertEqual(clock.day_set("sat-mon"), [0, 5, 6])
        self.assertEqual(clock.day_set("Tue and Thu"), [1, 3])
        london = ZoneInfo("Europe/London")
        before = datetime(2027, 3, 27, 9, 30, tzinfo=london).timestamp()  # clocks change on the 28th
        self.assertEqual(datetime.fromtimestamp(clock.following("09:30", "daily", "Europe/London", before), london).strftime("%d %H:%M"), "28 09:30")
        friday = datetime(2027, 1, 1, 10, 0, tzinfo=london).timestamp()
        self.assertEqual(datetime.fromtimestamp(clock.following("09:30", "mon-fri", "Europe/London", friday), london).strftime("%a"), "Mon")

    def test_jobs_belong_to_their_chat(self):
        self.ok("remind", text="call mum", when="2099-01-01T09:00")
        with self.as_("ct_b"):
            self.assertEqual(self.ok("scheduled"), "Nothing is planned.")
            self.refused("unschedule", number=1)
        self.assertIn("call mum", self.ok("scheduled"))
        for bad in ({"when": "2020-01-01T09:00"}, {"when": "soon"}, {"at": "25:00"}, {}, {"at": "09:00", "days": "someday"}, {"at": "09:00", "timezone": "Mars/One"}):
            self.refused("remind", text="x", **bad)

    def later(self, seconds=30):
        with store.change() as db:
            db.execute("UPDATE kit_jobs SET next=?", (time.time() - seconds,))

    def tick(self, answers):
        """answers: what fake catalex returns or raises, by its first two words"""
        (store.HOME / "data/agent.json").write_text(json.dumps(AGENT))
        self.calls = []

        def fake(*words, **more):
            self.calls.append((words, more))
            value = answers[" ".join(words[:2])]
            if isinstance(value, Exception):
                raise value
            return value
        with mock.patch.object(clock, "catalex", fake):
            return clock.tick_home()

    def test_a_reminder_is_sent_once(self):
        self.ok("remind", text="call mum", when="2099-01-01T09:00")
        self.later()
        self.assertEqual(self.tick({"messages send": {"status": "delivered"}}), [(1, "delivered")])
        words = self.calls[0][0]
        self.assertEqual((words[words.index("--to") + 1], words[words.index("--text") + 1]), ("ct_a", "call mum"))
        self.assertEqual(self.tick({}), [])
        self.assertEqual(self.ok("scheduled"), "Nothing is planned.")

    def test_a_retry_uses_the_same_key_and_words(self):
        self.ok("schedule_work", request="brief me", at="09:00", days="daily")
        self.later()
        answers = {"chats create": {"id": "C"}, "chats send": {"events": [{"type": "event", "payload": {"response": {"kind": "message", "text": "Good morning", "final": True}}}]},
                   "messages send": RuntimeError("OFFLINE")}
        self.assertEqual(self.tick(answers), [(1, "retry")])
        first = self.calls[-1][0]
        self.assertEqual(self.tick({"messages send": {"status": "delivered"}}), [(1, "delivered")])
        self.assertEqual(self.calls[-1][0], first)
        self.assertGreater(store.one("SELECT next FROM kit_jobs")["next"], time.time())

    def test_failures_and_missed_runs_are_visible(self):
        self.ok("remind", text="one", when="2099-01-01T09:00")
        self.later()
        for _ in range(clock.TRIES):
            state = self.tick({"messages send": RuntimeError("PROACTIVE_SEND_DISABLED")})
        self.assertEqual(state, [(1, "failed")])
        self.assertIn("PROACTIVE_SEND_DISABLED", self.ok("scheduled"))
        self.ok("remind", text="two", at="09:00")
        with store.change() as db:
            db.execute("UPDATE kit_jobs SET next=? WHERE id=2", (time.time() - clock.GRACE - 60,))
        self.assertEqual(self.tick({}), [(2, "missed")])

    def test_a_job_cancelled_during_a_run_is_not_sent(self):
        for text in ("one", "two"):
            self.ok("remind", text=text, when="2099-01-01T09:00")
        self.later()
        (store.HOME / "data/agent.json").write_text(json.dumps(AGENT))
        sent = []

        def fake(*words, **_):
            sent.append(words)
            self.ok("unschedule", number=2)
            return {"status": "delivered"}
        with mock.patch.object(clock, "catalex", fake):
            self.assertEqual(clock.tick_home(), [(1, "delivered"), (2, "cancelled")])
        self.assertEqual(len(sent), 1)

    def test_work_cancelled_while_thinking_is_not_sent(self):
        self.ok("schedule_work", request="brief me", at="09:00")
        self.later()
        (store.HOME / "data/agent.json").write_text(json.dumps(AGENT))

        def think(*_):
            self.ok("unschedule", number=1)
            return "hello"
        with mock.patch.object(clock, "think", think), mock.patch.object(clock, "catalex", side_effect=AssertionError("sent")):
            self.assertEqual(clock.tick_home(), [(1, "cancelled")])

    def test_numbers_are_never_reused(self):
        self.ok("remind", text="one", when="2099-01-01T09:00")
        self.ok("unschedule", number=1)
        self.assertTrue(self.ok("remind", text="two", when="2099-01-01T09:00").startswith("#2 "))

    def test_answers_are_read_in_both_shapes(self):
        answer, done = {"kind": "message", "text": "hi", "final": True}, {"payload": {"schema": "relay.turn.v1", "state": "completed"}}
        for payload in (answer, {"response": answer, "reply_to": "x"}):
            self.assertEqual(clock.final_text({"events": [{"payload": {"text": "working", "final": False}}, {"payload": payload}, done]}), "hi")
        self.assertEqual(clock.final_text({"events": [done]}), "")

    def test_nothing_to_send_stays_quiet(self):
        self.ok("schedule_work", request="only if urgent", at="09:00")
        self.later()
        self.assertEqual(self.tick({"chats create": {"id": "C"}, "chats send": {"events": [{"type": "event", "payload": {"response": {"kind": "message", "text": clock.QUIET, "final": True}}}]}}), [(1, "quiet")])

    def test_a_scheduled_turn_acts_for_the_right_chat_with_a_single_use_ticket(self):
        self.ok("schedule_work", request="brief me", at="09:00")
        self.later()
        seen = {}

        def turn(*words, text=None, **_):
            if words[:2] == ("chats", "send"):
                ticket = text.split("ticket ")[1].split("\n")[0]
                with self.as_("ct_scheduled"):
                    self.ok("act_for", ticket=ticket)
                    seen["ref"] = people.here()
                    people._acting = None
                    self.refused("act_for", ticket=ticket)
                return {"events": [{"type": "event", "payload": {"response": {"kind": "message", "text": "hi", "final": True}}}]}
            return {"id": "C", "status": "delivered"}
        (store.HOME / "data/agent.json").write_text(json.dumps(AGENT))
        with mock.patch.object(clock, "catalex", turn):
            self.assertEqual(clock.tick_home(), [(1, "delivered")])
        self.assertEqual(seen["ref"], "ct_a")


class LibraryTest(KitTest):
    def test_search_cites_updates_and_keeps_shelves_apart(self):
        text = "Refunds\n\nWe refund within 30 days.\n" + "filler words here\n" * 200 + "\nShipping takes 5 days to Leeds.\n"
        self.assertEqual(library.put("shared", "policy.md", "Policy", text, dated="2026-01-01"), "added")
        self.assertEqual(library.put("shared", "policy.md", "Policy", text, dated="2026-01-01"), "same")
        library.put("ct_a", "diary", "Diary", "my refund secret")
        found = library.search(["shared"], "how do refunds work?")
        self.assertEqual({f["source"] for f in found}, {"policy.md"})
        self.assertIn("30 days", found[0]["text"])
        self.assertGreater(library.search(["shared"], "shipping Leeds")[0]["line"], 100)
        self.assertEqual(library.put("shared", "policy.md", "Policy", "We refund within 14 days."), "changed")
        self.assertEqual(len(library.search(["shared"], "refund")), 1)
        self.assertEqual(library.search(["shared"], "Leeds"), [])
        self.assertTrue(library.remove("shared", "policy.md"))
        self.assertEqual(library.search(["shared"], "refund"), [])

    def test_questions_with_odd_characters_are_safe(self):
        library.put("shared", "a", "A", "C++ and \"quotes\" cost $5")
        for question in ('"', "* OR NEAR(", "what is the", "quotes' --", "é"):
            library.search(["shared"], question)
        self.assertEqual(len(library.search(["shared"], "quotes")), 1)


class OutsideTest(KitTest):
    def slack(self, answers):
        self.sent = []

        def ask(service, method, url, headers=None, query=None, body=None, form=None, raw=False):
            self.sent.append((url.rsplit("/", 1)[1], form))
            return answers[url.rsplit("/", 1)[1]].pop(0)
        return mock.patch.object(web, "ask", ask), mock.patch.object(keys, "load", lambda name: {"bot": "xoxb-1"})

    def test_slack_messages_people_and_reads_every_page_of_replies(self):
        a, b = self.slack({"conversations.open": [{"ok": True, "channel": {"id": "D1"}}], "chat.postMessage": [{"ok": True, "channel": "D1", "ts": "1.0"}],
                           "conversations.replies": [{"ok": True, "messages": [{"ts": "1.0"}, {"ts": "2.0"}], "response_metadata": {"next_cursor": "n"}}, {"ok": True, "messages": [{"ts": "3.0"}]}]})
        with a, b:
            self.assertEqual(slack.post("U1", "hello"), ("D1", "1.0"))
            self.assertEqual([m["ts"] for m in slack.replies("D1", "1.0")], ["2.0", "3.0"])
        self.assertEqual(self.sent[-1][1]["cursor"], "n")

    def test_slack_refusals_say_what_to_do(self):
        a, b = self.slack({"chat.postMessage": [{"ok": False, "error": "not_in_channel"}]})
        with a, b, self.assertRaisesRegex(mcp.Refused, "invite"):
            slack.post("C1", "x")
        with mock.patch.object(keys, "load", lambda name: None), self.assertRaisesRegex(mcp.Refused, "isn't connected"):
            slack.post("C1", "x")

    def test_slack_asks_only_for_the_listed_permissions(self):
        made = slack.manifest({"name": "Standup", "bot": ["im:write", "chat:write"]})
        self.assertEqual(made["oauth_config"]["scopes"], {"bot": ["chat:write", "im:write"]})

    def test_google_sign_in_that_ended_says_so(self):
        google._access.update(token=None, until=0)
        with mock.patch.object(keys, "load", lambda name: {"client_id": "i", "client_secret": "s", "refresh_token": "r"}), \
                mock.patch.object(web, "ask", mock.Mock(side_effect=web.Failed("x", 400))), self.assertRaisesRegex(mcp.Refused, "has ended"):
            google.ask("GET", google.CALENDAR)

    def test_only_secure_addresses(self):
        with self.assertRaises(web.Failed):
            web.ask("X", "GET", "http://example.com")

    @unittest.skipUnless(sys.platform == "darwin", "Keychain")
    def test_keychain_round_trip(self):
        value = {"bot": 'xoxb-"quoted" é'}
        try:
            keys.save("kit-test", value)
            self.assertEqual(keys.load("kit-test"), value)
        finally:
            keys.forget("kit-test")
        self.assertIsNone(keys.load("kit-test"))


if __name__ == "__main__":
    unittest.main()
