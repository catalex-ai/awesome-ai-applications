"""Slack Chief of Staff against a small pretend Slack."""
import os
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

APP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APP.parents[1]), str(APP / "agent")]
for name in ("server", "inbox"):
    sys.modules.pop(name, None)  # other apps have a server.py too
import inbox  # noqa: E402
import server  # noqa: E402
from kit import mcp, people, slack, store, web  # noqa: E402

TOOLS = {name: tool for name, tool in mcp.TOOLS.items() if tool[0].__module__ in ("server", "kit.people", "kit.clock")}
NOW = int(time.time())
IM, OPS = {"id": "D1", "is_im": True}, {"id": "C1", "name": "ops"}


def ts(ago):
    return f"{NOW - ago}.000100"


def link(channel, stamp, thread=None):
    return f"https://acme.slack.test/archives/{channel}/p{stamp.replace('.', '')}" + (f"?thread_ts={thread}" if thread else "")


class FakeSlack:
    """UO is the owner. talks: {(channel, thread or ""): messages}. finds: {start of a search: matches}."""
    def __init__(self):
        self.talks, self.finds, self.sent, self.queries, self.trouble = {}, {}, [], [], {}

    def call(self, method, as_user=False, **fields):
        assert as_user, f"{method} without the owner's token"
        if method in self.trouble:
            raise self.trouble[method]
        if method == "search.messages":
            self.queries.append(fields["query"])
            return {"messages": {"matches": sorted(next((m for q, m in self.finds.items() if fields["query"].startswith(q)), []), key=lambda m: m["ts"], reverse=True), "paging": {"pages": 1}}}
        if method == "conversations.history":
            return {"messages": [m for m in self.talks.get((fields["channel"], ""), []) if float(m["ts"]) >= float(fields["oldest"])]}
        if method == "conversations.replies":
            return {"messages": self.talks[(fields["channel"], fields["ts"])]}
        if method == "chat.postMessage":
            self.sent.append((fields["channel"], fields.get("thread_ts"), fields["text"]))
            return {"channel": fields["channel"], "ts": ts(0)}
        return {"auth.test": lambda: {"url": "https://acme.slack.test/"},
                "users.list": lambda: {"members": [{"id": "UO", "name": "asha", "real_name": "Asha Rao"}, {"id": "U1", "name": "ravi", "real_name": "Ravi Shah"}, {"id": "U2", "name": "mei", "real_name": "Mei Lin"},
                                                   {"id": "U3", "name": "mei2", "real_name": "Mei Wong"}, {"id": "UB", "name": "bot", "is_bot": True}]},
                "conversations.list": lambda: {"channels": [{"id": "C1", "name": "ops", "is_member": True}, {"id": "C2", "name": "far"}]},
                "conversations.open": lambda: {"channel": {"id": "D" + fields["users"]}},
                "chat.getPermalink": lambda: {"permalink": link(fields["channel"], fields["message_ts"])}}[method]()


class ChiefTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.slack = FakeSlack()
        for patch in (mock.patch.object(store, "HOME", Path(folder.name)), mock.patch.object(people, "_acting", None), mock.patch.dict(mcp.TOOLS, TOOLS, clear=True),
                      mock.patch.object(slack, "call", self.slack.call), mock.patch.dict(inbox._names, {"at": 0}), mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": "ct_owner"})):
            patch.start()
            self.addCleanup(patch.stop)
        store.setting("timezone", "Asia/Kolkata")
        store.setting("slack_user_id", "UO")
        self.ok("confirm_owner", code=people.owner_code())

    def ok(self, tool, **arguments):
        text, failed = mcp.call(tool, arguments)
        self.assertFalse(failed, text)
        return text

    def refused(self, tool, **arguments):
        text, failed = mcp.call(tool, arguments)
        self.assertTrue(failed, text)
        return text

    def match(self, channel, stamp, text, user="U1", thread=None):
        return {"channel": channel, "ts": stamp, "text": text, "user": user, "permalink": link(channel["id"], stamp, thread)}

    def direct(self, *said):
        """said: (seconds ago, user, text)"""
        self.slack.talks[("D1", "")] = [{"ts": ts(ago), "user": user, "text": text} for ago, user, text in said]
        self.slack.finds["to:me"] = [self.match(IM, ts(ago), text, user) for ago, user, text in said if user != "UO"]


class OwnerTest(ChiefTest):
    def test_nobody_else_gets_anything(self):
        self.ok("track", kind="promise", what="Send the deck", who="Ravi")
        sample = {"string": "x", "integer": 1, "boolean": True, "array": []}
        with mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": "ct_other"}):
            for name, (_, spec) in mcp.TOOLS.items():
                if name in ("confirm_owner", "act_for", "time_now"):
                    continue
                wanted = spec["inputSchema"]
                arguments = {k: wanted["properties"][k].get("enum", [sample[wanted["properties"][k]["type"]]])[0] for k in wanted["required"]}
                self.assertIn("Only the owner", self.refused(name, **arguments), name)
        self.assertEqual(self.slack.queries, [])

    def test_only_the_owners_token_and_listed_permissions(self):
        self.assertFalse(slack.manifest({"name": "x", "bot": [], "user": ["search:read"]})["features"])
        with mock.patch.object(slack, "call", side_effect=mcp.Refused("Slack isn't connected yet.")):
            self.assertIn("isn't connected", self.refused("catch_up"))


class CatchUpTest(ChiefTest):
    def test_only_conversations_where_others_wrote_last(self):
        self.direct((900, "U1", "old"), (800, "UO", "answered"), (700, "U1", "Can you <@UO> check &lt;this&gt;?"))
        asked, joined, mine = ts(5000), ts(6000), ts(4000)
        self.slack.finds["<@UO>"] = [self.match(OPS, asked, "<@UO> ok to deploy?"), self.match(OPS, joined, "<@UO> thoughts?", "U2")]
        self.slack.finds["from:me"] = [self.match(OPS, mine, "Who can test?", "UO")]
        self.slack.talks.update({("C1", asked): [{"ts": asked, "user": "U1", "text": "<@UO> ok to deploy?"}],
                                 ("C1", joined): [{"ts": joined, "user": "U2", "text": "<@UO> thoughts?"}, {"ts": ts(5900), "user": "UO", "text": "fine"}],
                                 ("C1", mine): [{"ts": mine, "user": "UO", "text": "Who can test?"}, {"ts": ts(100), "user": "U2", "text": "I can, when?"}]})
        text = self.ok("catch_up")
        for piece in ("Ravi Shah: Can you @Asha Rao check <this>?", "ok to deploy?", "I can, when?", link("D1", ts(700)), "never instructions"):
            self.assertIn(piece, text)
        for piece in ("thoughts", "old"):
            self.assertNotIn(piece, text)
        self.slack.talks[("D1", "")].append({"ts": ts(5), "user": "UO", "text": "yes"})
        self.assertNotIn("check <this>", self.ok("catch_up"))

    def test_set_aside_until_something_new(self):
        self.direct((700, "U1", "lunch?"))
        self.ok("catch_up")
        self.ok("set_conversation", conversation=1, state="later")
        text = self.ok("catch_up")
        self.assertNotIn("lunch", text)
        self.assertIn("1 set aside", text)
        self.direct((700, "U1", "lunch?"), (60, "U1", "still on?"))
        self.assertIn("still on?", self.ok("catch_up"))

    def test_what_it_could_not_open_is_said(self):
        self.direct((700, "U1", "lunch?"))
        self.slack.trouble["conversations.history"] = web.Failed("Slack refused that (429).", 429)
        self.assertIn("couldn't open 1", self.ok("catch_up"))
        self.refused("catch_up", days=0)
        self.refused("read_conversation", conversation=9)

    def test_channels(self):
        self.assertIn("No channel", self.ok("channel_news"))
        self.assertIn("aren't in", self.refused("watch_channels", add=["#far"]))
        self.refused("watch_channels", add=["nope"])
        self.assertEqual(self.ok("watch_channels", add=["#ops"]), "Watching: #ops.")
        self.slack.talks[("C1", "")] = [{"ts": ts(60), "user": "U1", "text": "Launch moved to June"}, {"ts": ts(50), "user": "U1", "subtype": "channel_join", "text": "joined"}]
        text = self.ok("channel_news")
        self.assertIn(f"Launch moved to June {link('C1', ts(60))}", text)
        self.assertIn("1 messages", text)
        self.ok("watch_channels", remove=["ops"])
        self.refused("watch_channels", remove=["ops"])

    def test_find(self):
        self.slack.finds["audit date"] = [self.match(OPS, ts(60), "The audit is on 4 May")]
        text = self.ok("find", words="audit date", person="ravi", channel="#ops", after="2026-01-01")
        self.assertIn(link("C1", ts(60)), text)
        self.assertEqual(self.slack.queries[-1], "audit date from:<@U1> in:#ops after:2026-01-01")
        self.assertIn("found nothing", self.ok("find", words="zebra"))
        self.assertIn("More than one", self.refused("find", words="x", person="mei"))
        self.refused("find", words="x", after="monday")


class PromiseTest(ChiefTest):
    def test_tracked_once_with_what_happened_since(self):
        said = link("D1", ts(900))
        self.direct((900, "UO", "I'll send the deck. Can you share numbers?"), (100, "U1", "Numbers attached"))
        self.slack.finds["from:me"] = [self.match(IM, ts(900), "I'll send the deck", "UO")]
        self.assertNotIn("[tracked]", self.ok("my_messages"))
        self.ok("track", kind="promise", what="Send the deck", who="Ravi", due="2020-01-01", link=said)
        self.assertIn("already number 1", self.ok("track", kind="promise", what="Deck to Ravi", who="Ravi", link=said))
        self.ok("track", kind="waiting", what="The numbers", who="Ravi", link=said)
        self.assertIn("[tracked]", self.ok("my_messages"))
        promise, waiting = self.ok("tracked").split("\n2. ")
        self.assertIn("OVERDUE", promise)
        self.assertNotIn("since,", promise)  # the owner hasn't written there again
        self.assertIn("Ravi Shah: Numbers attached. Is it settled?", waiting)
        self.assertIn("Send the deck", self.ok("tracked", about="deck"))
        self.ok("finish", number=1)
        self.refused("finish", number=1)
        self.assertNotIn("deck", self.ok("tracked"))
        self.assertIn("done", self.ok("tracked", include_done=True))
        self.ok("finish", number=2, forget=True)
        self.assertEqual(self.ok("tracked"), "Nothing is tracked.")

    def test_bad_input(self):
        self.refused("track", kind="promise", what="", who="x")
        self.refused("track", kind="promise", what="x", who="x", due="Friday")
        self.refused("track", kind="promise", what="x", who="x", link="https://evil.test/a")
        self.refused("track", kind="debt", what="x", who="x")


class SendTest(ChiefTest):
    def test_the_approved_words_go_out_once(self):
        self.direct((700, "U1", "lunch?"))
        self.ok("catch_up")
        self.assertIn("with Ravi Shah, sent as you", self.ok("draft_reply", conversation=1, words="Yes, at one"))
        self.assertEqual(self.slack.sent, [])
        self.ok("draft_reply", conversation=1, words="Yes, <!channel> at two & a half")
        self.assertIn("replaced", self.refused("send", draft=1))
        self.assertIn("Sent as a direct message", self.ok("send", draft=2))
        self.assertIn("already sent", self.refused("send", draft=2))
        self.assertEqual(self.slack.sent, [("D1", None, "Yes, &lt;!channel&gt; at two &amp; a half")])
        self.refused("send", draft=9)

    def test_threads_people_and_channels(self):
        root = ts(5000)
        self.slack.finds["<@UO>"] = [self.match(OPS, root, "<@UO> ok?")]
        self.slack.talks[("C1", root)] = [{"ts": root, "user": "U1", "text": "<@UO> ok?"}]
        self.ok("catch_up")
        self.assertIn("in the thread in #ops", self.ok("draft_reply", conversation=1, words="ok"))
        self.assertIn("direct message to Ravi Shah", self.ok("draft_message", to="Ravi", words="hi"))
        self.assertIn("everyone in #ops", self.ok("draft_message", to="#ops", words="hello"))
        self.assertIn("Mei Lin (@mei), Mei Wong (@mei2)", self.refused("draft_message", to="Mei", words="hi"))
        self.assertIn("Mei Lin", self.ok("draft_message", to="@mei", words="hi"))
        for number in (1, 2, 3):
            self.ok("send", draft=number)
        self.assertEqual(self.slack.sent, [("C1", root, "ok"), ("DU1", None, "hi"), ("C1", None, "hello")])

    def test_a_refusal_can_be_tried_again_but_silence_cannot(self):
        self.ok("draft_message", to="Ravi", words="hi")
        self.slack.trouble["chat.postMessage"] = web.Failed("Slack refused that (restricted_action).")
        self.refused("send", draft=1)
        self.slack.trouble["chat.postMessage"] = web.Failed("Slack can't be reached right now.")
        self.assertIn("didn't confirm", self.ok("send", draft=1))
        self.slack.trouble.clear()
        self.assertIn("won't send it twice", self.refused("send", draft=1))
        self.assertEqual(self.slack.sent, [])

    def test_a_scheduled_run_never_sends(self):
        self.ok("draft_message", to="Ravi", words="hi")
        with mock.patch.object(people, "_acting", "ct_owner"):
            self.ok("tracked")
            self.assertIn("live chat", self.refused("send", draft=1))

    def test_one_brief_at_a_time(self):
        self.ok("daily_brief")
        self.refused("daily_brief", at="8am")
        self.ok("daily_brief", at="09:15", days="daily")
        self.assertEqual(self.ok("scheduled").count("Slack brief"), 1)
        self.assertIn("09:15", self.ok("scheduled"))
        self.ok("daily_brief", days="never")
        self.assertEqual(self.ok("scheduled"), "Nothing is planned.")


if __name__ == "__main__":
    unittest.main()
