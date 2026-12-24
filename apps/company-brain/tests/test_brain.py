"""Company Brain: what is read, who may read it, and the decision log."""
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

APP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APP.parents[1]), str(APP / "agent")]
for name in ("server", "sources", "readers"):
    sys.modules.pop(name, None)  # other apps have a server.py too
import readers  # noqa: E402
import server  # noqa: E402
import sources  # noqa: E402
from kit import library, mcp, people, slack, store  # noqa: E402

TOOLS = {name: tool for name, tool in mcp.TOOLS.items() if tool[0].__module__ in ("server", "kit.people", "kit.clock")}
NOW = int(time.time())


class FakeSlack:
    """The few Slack methods the app uses, with one channel."""
    def __init__(self):
        self.messages, self.threads, self.error, self.member = [], {}, None, True

    def call(self, method, as_user=False, **fields):
        assert not as_user
        if self.error and method.startswith("conversations.history"):
            raise mcp.Refused(self.error)
        return {"auth.test": lambda: {"url": "https://acme.slack.test/"},
                "users.list": lambda: {"members": [{"id": "U1", "name": "asha", "real_name": "Asha"}]},
                "conversations.list": lambda: {"channels": [{"id": "C1", "name": "ops", "is_member": self.member}]},
                "conversations.history": lambda: {"messages": self.messages},
                "conversations.replies": lambda: {"messages": self.threads[fields["ts"]]}}[method]()


class BrainTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        base = Path(folder.name).resolve()
        self.docs = base / "Handbook"
        self.docs.mkdir()
        self.slack = FakeSlack()
        for patch in (mock.patch.object(store, "HOME", base / "agent"), mock.patch.object(people, "_acting", None), mock.patch.dict(mcp.TOOLS, TOOLS, clear=True),
                      mock.patch.object(slack, "call", self.slack.call), mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": "ct_owner"})):
            patch.start()
            self.addCleanup(patch.stop)
        store.setting("timezone", "Asia/Kolkata")
        self.ok("confirm_owner", code=people.owner_code())

    def as_(self, ref):
        return mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": ref})

    def ok(self, tool, **arguments):
        text, failed = mcp.call(tool, arguments)
        self.assertFalse(failed, text)
        return text

    def refused(self, tool, **arguments):
        text, failed = mcp.call(tool, arguments)
        self.assertTrue(failed, text)
        return text

    def write(self, name, text):
        path = self.docs / name
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(text)
        return path


class FolderTest(BrainTest):
    def test_answers_carry_source_line_date_and_link(self):
        path = self.write("people/leave policy.md", "# Leave\n\nEveryone gets 20 days of holiday.\n")
        os.utime(path, (1767260000, 1767260000))
        self.ok("add_source", kind="folder", where=str(self.docs), weblink="https://files.example/handbook/")
        text = self.ok("search", question="how many holiday days?")
        for piece in ("people/leave policy.md, line 1", "2026-01-01", "20 days", "https://files.example/handbook/people/leave%20policy.md"):
            self.assertIn(piece, text)
        self.assertIn("Say you don't know", self.ok("search", question="parking permits"))

    def test_changed_and_deleted_files_are_followed(self):
        old, gone = self.write("a.md", "The office opens at nine."), self.write("b.md", "Badges are blue.")
        self.ok("add_source", kind="folder", where=str(self.docs))
        old.write_text("The office opens at ten sharp.")
        gone.unlink()
        self.assertIn("1 changed, 1 removed", self.ok("update_sources"))
        self.assertIn("ten sharp", self.ok("search", question="office opens"))
        self.assertIn("Nothing found", self.ok("search", question="badges"))
        self.assertIn("nothing new", self.ok("update_sources"))

    def test_a_question_reads_old_sources_again(self):
        self.write("a.md", "Desk one.")
        self.ok("add_source", kind="folder", where=str(self.docs))
        self.write("b.md", "The printer is upstairs.")
        self.assertIn("Nothing found", self.ok("search", question="printer"))
        with store.change() as db:
            db.execute("UPDATE sources SET checked=0")
        self.assertIn("upstairs", self.ok("search", question="printer"))

    def test_a_missing_folder_never_wipes_what_is_known(self):
        self.write("a.md", "The office opens at nine.")
        self.ok("add_source", kind="folder", where=str(self.docs))
        away = self.docs.rename(self.docs.with_name("away"))
        self.assertIn("isn't there right now", self.ok("update_sources"))
        self.docs.mkdir()
        self.assertIn("kept what I knew", self.ok("update_sources"))
        self.assertIn("opens at nine", self.ok("search", question="office opens"))
        self.assertIn("may be out of date", self.ok("search", question="office opens"))
        self.docs.rmdir()
        away.rename(self.docs)
        self.assertNotIn("Problem", self.ok("update_sources"))

    def test_links_hidden_files_and_unreadable_kinds_stay_out(self):
        secret = self.docs.parent / "secret.md"
        secret.write_text("The launch word is walrus.")
        (self.docs / "link.md").symlink_to(secret)
        self.write(".hidden.md", "walrus")
        self.write("photo.png", "walrus")
        self.write("empty.txt", "  ")
        self.write("ok.txt", "fine")
        self.ok("add_source", kind="folder", where=str(self.docs))
        self.assertIn("Nothing found", self.ok("search", question="walrus"))
        listed = self.ok("list_sources")
        self.assertIn("1 documents", listed)
        self.assertIn("photo.png (I can't read .png)", listed)
        self.assertIn("empty.txt (there is no text in it)", listed)

    def test_folders_that_hold_too_much_or_overlap_are_refused(self):
        self.write("in/a.md", "x")
        for bad in ("/", str(Path.home()), "docs", str(self.docs / "nope"), str(store.HOME.parent)):
            self.refused("add_source", kind="folder", where=bad)
        self.ok("add_source", kind="folder", where=str(self.docs))
        self.assertIn("overlaps", self.refused("add_source", kind="folder", where=str(self.docs / "in"), shelf="shared"))
        self.refused("add_source", kind="folder", where=str(self.docs), weblink="javascript:x")

    def test_formats(self):
        page = self.write("page.html", "<h1>Refunds</h1><p>Café refunds take 5 days.</p>")
        for kind in ("docx", "rtf"):
            subprocess.run(["/usr/bin/textutil", "-convert", kind, "-inputencoding", "UTF-8", str(page), "-output", str(self.docs / f"page.{kind}")], check=True)
            self.assertIn("Café refunds take 5 days.", readers.read(self.docs / f"page.{kind}"))
        self.assertIn("Café refunds", readers.read(page))
        self.assertEqual(readers.read(self.write("p.csv", 'Plan,Price\nPro,"4,000"\n')), "Plan | Price\nPlan: Pro; Price: 4,000")
        stream = b"BT /F1 12 Tf 72 700 Td (Invoices are due in 30 days) Tj ET"
        parts = [b"<</Type/Catalog/Pages 2 0 R>>", b"<</Type/Pages/Kids[3 0 R]/Count 1>>",
                 b"<</Type/Page/Parent 2 0 R/MediaBox[0 0 612 792]/Contents 4 0 R/Resources<</Font<</F1 5 0 R>>>>>>",
                 b"<</Length %d>>stream\n%s\nendstream" % (len(stream), stream), b"<</Type/Font/Subtype/Type1/BaseFont/Helvetica>>"]
        data, places = b"%PDF-1.4\n", []
        for number, part in enumerate(parts, 1):
            places.append(len(data))
            data += b"%d 0 obj%s endobj\n" % (number, part)
        start = len(data)
        data += b"xref\n0 6\n0000000000 65535 f \n" + b"".join(b"%010d 00000 n \n" % p for p in places) + b"trailer<</Size 6/Root 1 0 R>>\nstartxref\n%d\n%%%%EOF" % start
        (self.docs / "terms.pdf").write_bytes(data)
        self.assertIn("[page 1]\nInvoices are due in 30 days", readers.read(self.docs / "terms.pdf"))
        (self.docs / "bad.pdf").write_bytes(b"not a pdf")
        for bad in (self.docs / "bad.pdf", self.write("nul.txt", "a\0b")):
            with self.assertRaises(mcp.Refused):
                readers.read(bad)


class ShelfTest(BrainTest):
    def test_others_read_only_what_is_shared(self):
        self.write("pay.md", "The salary band for engineers is 9.")
        self.ok("add_source", kind="folder", where=str(self.docs))
        self.ok("remember", kind="decision", what="We will close the Pune office")
        with self.as_("ct_other"):
            self.assertIn("Nothing found", self.ok("search", question="salary band Pune office"))
            self.assertIn("No decision", self.ok("decisions"))
            self.assertIn("No decision", self.ok("decisions", about="Pune"))
            self.assertEqual(self.ok("list_sources"), "Nothing is shared yet.")
            self.refused("open_document", id="1/pay.md")
            for name, arguments in (("add_source", {"kind": "folder", "where": str(self.docs)}), ("move_source", {"number": 1, "shelf": "shared"}), ("remove_source", {"number": 1}),
                                    ("update_sources", {}), ("accept", {"number": 1, "shelf": "shared"}), ("forget", {"number": 1}), ("mark_replaced", {"old": 1, "new": 1})):
                self.assertIn("Only the owner", self.refused(name, **arguments))
        self.ok("move_source", number=1, shelf="shared")
        with self.as_("ct_other"):
            text = self.ok("search", question="salary band Pune office")
            self.assertIn("band for engineers", text)
            self.assertNotIn("file:", text)  # no paths from the owner's Mac
            self.assertNotIn("Pune office", text)
            self.assertIn("band for engineers", self.ok("open_document", id="1/pay.md"))
        self.ok("move_source", number=1, shelf="private")
        with self.as_("ct_other"):
            self.assertIn("Nothing found", self.ok("search", question="salary band"))

    def test_updates_after_a_move_stay_on_the_new_shelf(self):
        path = self.write("a.md", "Old words.")
        self.ok("add_source", kind="folder", where=str(self.docs), shelf="shared")
        self.ok("move_source", number=1, shelf="private")
        path.write_text("Fresh secret words.")
        self.ok("update_sources")
        self.assertEqual([d["shelf"] for d in library.sources(["private", "shared"])], ["private"])

    def test_what_others_tell_waits_for_the_owner(self):
        with self.as_("ct_other"):
            self.assertIn("Passed on as #1", self.ok("remember", kind="idea", what="Sell mugs", who="Ravi", shelf="shared"))
            self.assertIn("Sell mugs", self.ok("suggestions"))
            self.assertIn("Nothing found", self.ok("search", question="mugs"))
        with self.as_("ct_third"):
            self.assertEqual(self.ok("suggestions"), "Nothing is waiting.")
        self.assertIn("Nothing found", self.ok("search", question="mugs"))
        self.assertIn("Ravi", self.ok("suggestions"))
        self.ok("accept", number=1, shelf="shared")
        self.refused("accept", number=1, shelf="shared")
        with self.as_("ct_third"):
            self.assertIn("Sell mugs", self.ok("search", question="mugs"))
        with self.as_("ct_other"):
            for n in range(server.MOST_WAITING):
                self.ok("remember", kind="idea", what=f"idea {n}")
            self.refused("remember", kind="idea", what="one more")

    def test_a_scheduled_run_reads_but_never_shares(self):
        self.write("a.md", "x marks")
        self.ok("add_source", kind="folder", where=str(self.docs))
        self.assertIn("07:00", self.ok("scheduled"))
        with mock.patch.object(people, "_acting", "ct_owner"), self.as_("ct_scheduler"):
            self.ok("update_sources")
            for name, arguments in (("move_source", {"number": 1, "shelf": "shared"}), ("remember", {"kind": "note", "what": "x", "shelf": "shared"})):
                self.assertIn("live chat", self.refused(name, **arguments))

    def test_removing_a_source_forgets_it(self):
        self.write("a.md", "Otters nap.")
        self.ok("add_source", kind="folder", where=str(self.docs))
        self.ok("remove_source", number=1)
        self.assertIn("Nothing found", self.ok("search", question="otters"))
        self.assertTrue((self.docs / "a.md").exists())


class DecisionTest(BrainTest):
    def test_replaced_decisions_say_so(self):
        self.ok("remember", kind="decision", what="Ship releases on Friday", why="End of sprint", who="Asha", when="2026-01-10", shelf="shared")
        self.assertIn("#1 decision", self.ok("remember", kind="decision", what="Ship releases on Tuesday"))  # points at the close one
        self.assertIn("Other people now see that #1 is no longer current", self.ok("mark_replaced", old=1, new=2))
        text = self.ok("search", question="when do we ship releases?")
        self.assertIn("NO LONGER CURRENT: replaced by #2", text)
        with self.as_("ct_other"):  # the new one is private
            text = self.ok("decisions")
            self.assertIn("isn't shared", text)
            self.assertNotIn("Tuesday", text)
        self.assertNotIn("Friday (", self.ok("decisions", include_replaced=False))
        self.assertIn("can't replace itself", self.refused("mark_replaced", old=2, new=1))
        self.refused("mark_replaced", old=1, new=2)
        self.ok("forget", number=2)
        self.assertIn("Friday Why: End of sprint CURRENT.", self.ok("decisions"))

    def test_bad_input(self):
        self.refused("remember", kind="decision", what=" ")
        self.refused("remember", kind="decision", what="x", when="soon")
        self.refused("remember", kind="decision", what="x", replaces=9)
        self.refused("remember", kind="rumour", what="x")
        self.assertIn("No decision", self.ok("decisions"))

    def test_an_update_points_at_documents_that_may_disagree(self):
        path = self.write("release.md", "Nothing about it.")
        self.ok("remember", kind="decision", what="Ship releases on Tuesday")
        self.ok("add_source", kind="folder", where=str(self.docs))
        path.write_text("Releases always ship on Friday.")
        text = self.ok("update_sources")
        self.assertIn("Compare these", text)
        self.assertIn("always ship on Friday", text)


class SlackTest(BrainTest):
    def setUp(self):
        super().setUp()
        self.slack.messages = [{"ts": f"{NOW - 900}.000100", "user": "U1", "text": "Who has the <https://x.test/a|spare key>? <@U1> &amp; co", "reply_count": 1, "latest_reply": "1"},
                               {"ts": f"{NOW - 800}.000100", "user": "U9", "text": "Lunch is at one"}, {"ts": f"{NOW - 700}.0", "subtype": "channel_join", "text": "joined"}]
        self.slack.threads = {f"{NOW - 900}.000100": [self.slack.messages[0], {"ts": f"{NOW - 850}.000200", "user": "U1", "text": "Reception keeps it"}]}

    def test_threads_become_answers_with_links(self):
        self.ok("add_source", kind="slack", where="#ops")
        text = self.ok("search", question="spare key")
        self.assertIn("Asha", text)
        self.assertIn("@Asha & co", text)
        self.assertIn("Reception keeps it", text)
        self.assertIn(f"https://acme.slack.test/archives/C1/p{NOW - 900}000100", text)
        self.assertIn("nothing new", self.ok("update_sources"))
        self.slack.messages.pop(1)
        self.assertIn("1 removed", self.ok("update_sources"))
        self.assertIn("Nothing found", self.ok("search", question="lunch"))

    def test_trouble_keeps_what_is_known(self):
        self.ok("add_source", kind="slack", where="ops", shelf="shared")
        self.slack.error = "The Slack app isn't in that channel."
        self.assertIn("Problem: The Slack app isn't in that channel.", self.ok("update_sources"))
        self.assertIn("Reception", self.ok("search", question="spare key"))
        with self.as_("ct_other"):
            self.assertNotIn("isn't in that channel", self.ok("search", question="spare key"))

    def test_the_app_must_be_invited(self):
        self.slack.member = False
        self.assertIn("/invite", self.refused("add_source", kind="slack", where="ops"))
        self.assertIn("can't see", self.refused("add_source", kind="slack", where="secret"))

    def test_many_threads_are_read_over_several_updates(self):
        root = self.slack.messages[0]
        self.slack.messages.append({**root, "ts": f"{NOW - 600}.000100", "text": "Second thread"})
        self.slack.threads[f"{NOW - 600}.000100"] = [self.slack.messages[-1]]
        with mock.patch.object(sources, "THREADS", 1):
            self.assertIn("1 threads are still to be read", self.ok("add_source", kind="slack", where="ops"))
            self.assertIn("1 added", self.ok("update_sources"))


if __name__ == "__main__":
    unittest.main()
