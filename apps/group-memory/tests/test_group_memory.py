"""Group Memory: groups stay apart, forgetting is complete, reminders follow what they are about."""
import importlib.util
import json
import os
import sys
import tempfile
import time
import unittest
from datetime import datetime
from pathlib import Path
from unittest import mock

APP = Path(__file__).resolve().parents[1]
sys.path.insert(0, str(APP.parents[1]))
from kit import clock, mcp, people, store  # noqa: E402

spec = importlib.util.spec_from_file_location("group_memory", APP / "agent/server.py")
server = importlib.util.module_from_spec(spec)
spec.loader.exec_module(server)


class GroupMemoryTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for patch in (mock.patch.object(store, "HOME", Path(folder.name)), mock.patch.object(people, "_acting", None),
                      mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": "g_goa"})):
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

    def goa(self):
        self.ok("save", read_to=12, items=[
            {"kind": "decision", "text": "Beach house", "message": 8},
            {"kind": "task", "text": "Book the house", "who": "Maya", "day": "2099-01-05", "message": 4},
            {"kind": "list", "list": "Shopping", "text": "ice", "message": 11}, {"kind": "list", "list": "shopping", "text": "snorkel", "message": 11}])

    def test_each_group_sees_only_its_own(self):
        self.goa()
        self.ok("remind_about", number=2, when="2099-01-04T09:00")
        with self.as_("g_work"):
            self.assertIn("Nothing is saved yet", self.ok("memory"))
            for name, more in (("change", {"text": "x"}), ("done", {}), ("remind_about", {"when": "2099-01-01T09:00"})):
                self.assertIn("no #2 in this chat", self.refused(name, number=2, **more))
            self.refused("forget", numbers=[2])
            self.refused("forget", reminders=[1])
            self.assertIn("erase 0 things", self.refused("forget_everything"))
            self.ok("forget_everything", count=0)
            self.assertIn("Saved #1 ", self.ok("save", items=[{"kind": "note", "text": "standup moved"}]))
            code = people.owner_code()
            self.ok("confirm_owner", code=code)  # the owner has no way into another group either
            self.assertNotIn("Beach", self.ok("memory"))
        self.assertIn("Beach house", self.ok("memory"))
        self.assertNotIn("standup", self.ok("memory"))
        with self.as_(""):
            self.assertIn("can't tell which chat", self.refused("memory"))

    def test_memory_is_grouped_filtered_and_keeps_the_place(self):
        self.goa()
        text = self.ok("memory")
        self.assertIn("Messages read up to m12", text)
        self.assertEqual(text.count("Lists: "), 1)
        self.assertIn("#2 Book the house | 2099-01-05 | Maya, m4", text)
        self.assertNotIn("Beach", self.ok("memory", after_message=8))
        self.assertIn("ice", self.ok("memory", after_message=8))
        self.assertIn("Maya", self.ok("memory", search="maya HOUSE"))
        self.ok("done", number=2)
        self.assertNotIn("Maya", self.ok("memory"))
        self.assertIn("(done)", self.ok("memory", with_done=True))
        self.ok("done", number=2, undo=True)
        self.assertIn("Maya", self.ok("memory", kind="task"))

    def test_reading_the_same_messages_twice_saves_nothing_twice(self):
        self.goa()
        self.assertEqual(self.ok("save", items=[{"kind": "decision", "text": "beach house", "message": 8}]).split(":")[0], "Already saved")
        self.assertEqual(store.one("SELECT count(*) AS n FROM items")["n"], 4)

    def test_forgetting_removes_every_copy_and_it_stays_forgotten(self):
        self.goa()
        self.ok("remind_about", number=4, when="2099-01-04T09:00")
        with store.change() as db:  # a round-up that repeated it, already delivered
            db.execute("INSERT INTO kit_runs(job,due,state,text,updated) VALUES(77,1,'delivered','bring the snorkel',?)", (time.time(),))
        self.ok("forget", numbers=[4])
        self.assertEqual(self.ok("scheduled"), "Nothing is planned.")
        for file in (store.HOME / "data").iterdir():
            self.assertNotIn(b"snorkel", file.read_bytes(), file.name)
        self.assertIn("asked me to forget", self.ok("save", items=[{"kind": "list", "list": "Shopping", "text": "snorkel", "message": 11}]))
        self.assertIn("Saved #5", self.ok("save", items=[{"kind": "list", "list": "Shopping", "text": "snorkel", "message": 30}]))  # numbers aren't used again

    def test_forgetting_everything_needs_the_count(self):
        self.goa()
        self.ok("remind", text="pay Sam", at="09:00")
        self.assertIn("erase 5 things", self.refused("forget_everything"))
        self.refused("forget_everything", count=4)
        self.ok("forget_everything", count=5)
        self.assertIn("Nothing is saved", self.ok("memory"))
        self.assertEqual(self.ok("scheduled"), "Nothing is planned.")

    def test_a_reminder_follows_its_plan(self):
        self.goa()
        self.assertIn("reminder Sun 2099-01-04 09:00", self.ok("remind_about", number=2, when="2099-01-04T09:00"))
        self.ok("remind_about", number=2, when="2099-01-04T10:00")
        self.assertEqual(len(store.rows("SELECT * FROM kit_jobs")), 1)
        self.assertIn("reminder Sun 2099-01-11 10:00", self.ok("change", number=2, day="2099-01-12", text="Book the villa"))
        self.assertIn("Reminder: Book the villa (Maya), Mon 12 Jan", self.ok("scheduled"))
        self.assertIn("in the past", self.ok("change", number=2, day="2020-01-01"))
        self.assertEqual(self.ok("scheduled"), "Nothing is planned.")

    def test_a_sent_reminder_is_not_mixed_up_with_a_newer_one(self):
        self.goa()
        self.ok("remind_about", number=2, when="2099-01-04T09:00")
        with store.change() as db:
            db.execute("DELETE FROM kit_jobs")  # it was delivered
        time.sleep(0.01)
        self.ok("remind", text="something else", when="2099-02-01T09:00")  # takes the same number
        self.assertNotIn("[reminder", self.ok("memory"))
        self.ok("done", number=2)
        self.ok("forget", numbers=[2])
        self.assertIn("something else", self.ok("scheduled"))

    def test_the_reminder_goes_to_the_group_that_asked(self):
        self.goa()
        self.ok("remind_about", number=2, when="2099-01-04T09:00")
        with store.change() as db:
            db.execute("UPDATE kit_jobs SET next=?", (time.time() - 5,))
        (store.HOME / "data/agent.json").write_text(json.dumps({"id": "AGENT1234", "channel": "C"}))
        with mock.patch.object(clock, "catalex", mock.Mock(return_value={"status": "delivered"})) as sent:
            self.assertEqual(clock.tick_home(), [(1, "delivered")])
        words = sent.call_args[0]
        self.assertEqual((words[words.index("--to") + 1], words[words.index("--text") + 1]), ("g_goa", "Reminder: Book the house (Maya), Mon 05 Jan"))

    def test_bad_input_saves_nothing(self):
        for bad in ({"text": "x"}, {"kind": "secret", "text": "x"}, {"kind": "note", "text": " "}, {"kind": "note", "text": "x" * 501}, {"kind": "note", "text": "x", "day": "Friday"},
                    {"kind": "note", "text": "x", "time": "25:00"}, {"kind": "note", "text": "x", "chat": "g_work"}, {"kind": "note", "text": 5}, {"kind": "note", "text": "x", "message": "m4"}):
            self.refused("save", items=[{"kind": "note", "text": "good"}, bad])
        self.assertIn("Nothing is saved", self.ok("memory"))
        self.refused("forget")
        self.refused("change", number=1, text="x")


if __name__ == "__main__":
    unittest.main()
