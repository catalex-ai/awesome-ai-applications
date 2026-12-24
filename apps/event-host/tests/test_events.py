"""Event Host: places under pressure, the waiting list, privacy, approvals and reminders."""
import json
import os
import re
import sys
import tempfile
import threading
import time
import unittest
from datetime import datetime, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "apps/event-host/agent")]
from kit import clock, mcp, people, store  # noqa: E402
import events  # noqa: E402
import server  # noqa: E402,F401

SOON = datetime.now().replace(hour=19, minute=0, second=0, microsecond=0) + timedelta(days=40)


def at(days=0, hour=19):
    return (SOON + timedelta(days=days)).replace(hour=hour).isoformat(timespec="minutes")


class Party(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        for patch in (mock.patch.object(store, "HOME", Path(folder.name)), mock.patch.object(people, "_acting", None), mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": "ct_host"})):
            patch.start()
            self.addCleanup(patch.stop)
        store.setting("timezone", clock.local_zone())
        with store.change() as db:
            db.execute("INSERT INTO kit_owner VALUES('ct_host')")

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

    def party(self, title="Garden party", **more):
        self.ok("create_event", **{**dict(title=title, starts=at(), place="12 Example Lane", places=4, plus_ones=2), **more})
        number = store.one("SELECT max(id) n FROM events")["n"]
        mark = re.search(r"Mark: (\w+)", self.ok("open_event", number=number))[1]
        self.ok("open_event", number=number, approve=mark)
        return number

    def comes(self, who, coming="yes", **more):
        with self.as_(f"ct_{who.lower()}"):
            return self.ok("rsvp", name=who, coming=coming, **more)

    def outbox(self, ref=None):
        return [(r["ref"], r["body"]) for r in store.rows("SELECT * FROM kit_jobs WHERE kind='text' ORDER BY id") if ref in (None, r["ref"])]


class PlacesTest(Party):
    def test_simultaneous_answers_never_overbook(self):
        number = self.party(places=5, plus_ones=1)
        e, results = store.one("SELECT * FROM events WHERE id=?", number), []
        start = threading.Barrier(16)

        def go(n):
            start.wait()
            results.append(events.answer(e, f"ct_{n}", f"Guest {chr(65 + n)}", "yes", n % 2, "", "", False)["state"])
        threads = [threading.Thread(target=go, args=(n,)) for n in range(16)]
        [t.start() for t in threads], [t.join() for t in threads]
        self.assertEqual(len(results), 16)
        total = store.one("SELECT sum(party) n FROM guests WHERE state='going'")["n"]
        self.assertEqual(total, 5)
        self.assertEqual(store.one("SELECT count(*) n FROM guests WHERE state='waiting'")["n"] + store.one("SELECT count(*) n FROM guests WHERE state='going'")["n"], 16)

    def test_the_waiting_list_moves_in_order_and_people_are_told(self):
        self.party()
        self.assertIn("coming, 3 people, with Bo and Cy, food: vegan", self.comes("Ana", plus_ones=2, companions="Bo and Cy", dietary="vegan"))
        self.assertIn("This is not a place yet", self.comes("Dee", plus_ones=2))
        self.assertIn("coming", self.comes("Eli"))
        self.comes("Fay"), self.comes("Gus")
        self.assertIn("no room for 2", self.refused_as("Eli", plus_ones=1))
        self.comes("Eli", "no")  # one place: Dee's three don't fit, Fay is next
        self.assertEqual([r for r, _ in self.outbox()], ["ct_fay"])
        self.assertIn("a place opened up at Garden party", self.outbox()[0][1])
        self.comes("Ana", "no")
        self.assertEqual([r for r, _ in self.outbox()], ["ct_fay", "ct_dee"])
        self.assertIn("Coming: 4 people", self.ok("headcount"))
        self.ok("change_event", places=6)
        self.assertEqual(self.outbox()[-1][0], "ct_gus")
        self.assertIn("already have a place", self.refused("change_event", places=2))

    def refused_as(self, who, **more):
        with self.as_(f"ct_{who.lower()}"):
            return self.refused("rsvp", name=who, coming="yes", **more)

    def test_changing_an_answer_keeps_the_rest_and_never_counts_twice(self):
        self.party()
        self.comes("Ana", plus_ones=1, dietary="nuts")
        self.assertIn("2 people, food: nuts", self.comes("ana"))
        self.assertNotIn("nuts", self.comes("Ana", dietary="none"))
        self.assertIn("at most", self.refused_as("Ana", plus_ones=3))
        with self.as_("ct_ana"):
            self.assertIn("already answered for Ana", self.refused("rsvp", name="Anna", coming="yes"))
            self.ok("rsvp", name="Ben", coming="maybe", another_person=True)
        self.assertEqual(store.one("SELECT sum(party) n FROM guests WHERE state='going'")["n"], 2)

    def test_answers_close(self):
        yesterday = str(datetime.now().date() - timedelta(days=1))
        self.party(answer_by=str(datetime.now().date()))
        self.comes("Ana")
        with store.change() as db:
            db.execute("UPDATE events SET answer_by=?", (yesterday,))
        self.assertIn("closed", self.refused_as("Bo"))
        self.comes("Ana", "no")
        self.ok("add_guest", name="Aunt May", plus_ones=1)  # the host still can
        with store.change() as db:
            db.execute("UPDATE events SET starts='2020-01-01T10:00'")
        self.assertIn("already started", self.refused_as("Ana"))


class PrivacyTest(Party):
    def test_guests_see_only_their_own(self):
        number = self.party()
        self.comes("Ana", dietary="kosher")
        with self.as_("ct_bo"):
            self.assertNotIn("Ana", self.ok("invitation"))
            self.assertIn("private", self.refused("who_is_coming"))
            for tool, arguments in (("headcount", {}), ("guest_list", {}), ("remove_guest", {"guest": 1}), ("change_event", {"places": 100}), ("write_message", {"text": "x"}), ("approve_message", {"message": 1}), ("set_fact", {"topic": "a", "answer": "b"}),
                                    ("cancel_event", {"number": number}), ("delete_event", {"number": number, "title": "Garden party"}), ("add_guest", {"name": "Bo"}), ("send_reminder", {"message": 1}), ("open_event", {"number": number}), ("message_limits", {"per_hour": 9, "per_day": 9})):
                self.assertIn("Only the owner", self.refused(tool, **arguments))
            self.ok("rsvp", name="Ana", coming="no")  # the same name in another chat is another guest
        self.assertIn("Coming: 1 person", self.ok("headcount"))
        self.ok("change_event", show_names=True)
        with self.as_("ct_bo"):
            text = self.ok("who_is_coming")
        self.assertEqual(text, "Coming: Ana.")

    def test_words_keep_events_apart(self):
        first, second = self.party(), self.party("Quiet dinner", need_word=True)
        self.assertIn("only needed when several", self.ok("headcount", number=first))
        self.assertIn("guests need it", self.ok("headcount", number=second))
        word = store.one("SELECT word FROM events WHERE id=?", second)["word"]
        with self.as_("ct_bo"):
            self.assertIn("Garden party", self.ok("invitation"))
            self.assertIn("which event", self.refused("invitation", number=second))
            self.refused("rsvp", name="Bo", coming="yes", number=second)
            self.assertIn("Quiet dinner", self.ok("invitation", word=word.upper()))
            self.ok("rsvp", name="Bo", coming="yes", number=second)
        with self.as_("ct_guesser"):
            for _ in range(10):
                self.refused("invitation", word="plumplum10")
            self.assertIn("Too many", self.refused("invitation", word=word))
        self.assertNotEqual(first, second)

    def test_drafts_are_invisible_and_forgetting_frees_the_place(self):
        self.ok("create_event", title="Secret", starts=at(), place="Here")
        with self.as_("ct_bo"):
            self.refused("invitation")
        self.ok("delete_event", number=1, title="secret")
        self.party(places=1)
        self.comes("Ana"), self.comes("Bo")
        with self.as_("ct_ana"):
            self.ok("forget_me")
        self.assertEqual(self.outbox()[0][0], "ct_bo")
        self.assertIsNone(store.one("SELECT 1 FROM guests WHERE name='Ana'"))

    def test_no_kit_scheduler_for_guests(self):
        self.assertFalse({"remind", "schedule_work", "scheduled", "unschedule"} & set(mcp.TOOLS))


class MessageTest(Party):
    def test_changes_reach_guests_only_after_the_yes_and_once(self):
        self.party()
        self.comes("Ana"), self.comes("Bo", "maybe"), self.comes("Cy", "no")
        self.ok("add_guest", name="Aunt May")
        text = self.ok("change_event", starts=at(1), place="Town Hall")
        self.assertIn("Guests don't know yet", text)
        self.ok("change_event", place="City Hall")
        self.assertEqual(self.outbox(), [])
        self.assertIn("already dropped", self.refused("approve_message", message=1))
        self.assertIn("2 chats", self.ok("approve_message", message=2))
        self.assertIn("already sent", self.refused("approve_message", message=2))
        self.assertEqual([r for r, _ in self.outbox()], ["ct_ana", "ct_bo"])
        self.assertIn("City Hall", self.outbox()[0][1])
        with self.as_("ct_ana"):
            self.assertIn("The host wrote on", self.ok("invitation"))

    def test_changing_the_start_keeps_the_length_and_bad_dates_are_refused(self):
        self.party(ends=at(0, 22))
        self.ok("change_event", starts=at(2, 12))
        self.assertEqual(store.one("SELECT ends FROM events")["ends"], at(2, 15))
        for more in ({"starts": "soon"}, {"starts": "2027-01-31"}, {"ends": at(-3)}, {"answer_by": "Friday"}, {"plus_ones": 99}, {}):
            self.refused("change_event", **more)
        self.refused("create_event", title="Old", starts="2020-01-01T10:00", place="x")

    def test_a_reminder_goes_to_whoever_comes_then_and_waits_if_the_event_moved(self):
        self.party()
        self.comes("Ana")
        self.ok("write_message", text="See you tomorrow at 7!", send_at=at(-1))
        self.refused("send_reminder", message=1)
        self.ok("approve_message", message=1)
        self.assertIn("isn't time", self.refused("send_reminder", message=1))
        self.assertIn("on hold", self.ok("change_event", starts=at(3)))
        self.assertIsNone(store.one("SELECT 1 FROM kit_jobs WHERE kind='ask'"))
        self.refused("send_reminder", message=1)
        self.ok("approve_message", message=1)
        self.comes("Bo")
        with store.change() as db:
            db.execute("UPDATE drafts SET send_at=? WHERE id=1", (time.time() - 5,))
            db.execute("UPDATE kit_jobs SET next=? WHERE kind='ask'", (time.time() - 5,))
        (store.HOME / "data/agent.json").write_text(json.dumps({"id": "AGENT123456", "channel": "C"}))
        sent = []

        def catalex(*words, text=None, **_):
            if words[:2] == ("chats", "send"):
                with self.as_("ct_scheduled"):
                    self.ok("act_for", ticket=text.split("ticket ")[1].split("\n")[0])
                    self.ok("send_reminder", message=1)
                people._acting = None
                return {"events": [{"payload": {"text": clock.QUIET, "final": True}}]}
            sent.append(words)
            return {"id": "C", "status": "delivered"}
        with mock.patch.object(clock, "catalex", catalex):
            self.assertEqual([s for _, s in clock.tick_home()], ["quiet"])
            self.assertEqual([s for _, s in clock.tick_home()], ["delivered", "delivered"])
            self.assertEqual(clock.tick_home(), [])
        self.assertEqual([w[w.index("--to") + 1] for w in sent if w[0] == "messages"], ["ct_ana", "ct_bo"])

    def test_a_missed_reminder_is_shown_and_can_still_go(self):
        self.party()
        self.comes("Ana")
        self.ok("write_message", text="Tomorrow!", send_at=at(-1)), self.ok("approve_message", message=1)
        with store.change() as db:
            db.execute("UPDATE drafts SET send_at=?", (time.time() - 9000,))
        self.assertIn("should have gone out", self.ok("headcount"))
        self.assertIn("1 chat.", self.ok("approve_message", message=1))
        self.assertIsNone(store.one("SELECT 1 FROM kit_jobs WHERE kind='ask'"))

    def test_questions_go_to_the_host_and_answers_need_a_yes(self):
        self.party()
        self.ok("set_fact", topic="Parking", answer="Free on Oak Road.")
        with self.as_("ct_bo"):
            self.assertIn("Parking: Free", self.ok("invitation"))
            self.ok("ask_host", question="Can I bring my dog?")
        self.assertIn("bring my dog", self.outbox("ct_host")[0][1])
        self.assertIn("not approved yet", self.ok("answer_question", question=1, text="Yes, on a lead.", save_as="Dogs"))
        self.assertEqual(self.outbox("ct_bo"), [])
        self.ok("approve_message", message=1)
        self.assertIn("on a lead", self.outbox("ct_bo")[0][1])
        self.assertIn("no open question", self.refused("answer_question", question=1, text="x"))
        with self.as_("ct_cy"):
            self.assertIn("Dogs: Yes", self.ok("invitation"))
            for _ in range(5):
                self.ok("ask_host", question="hm?")
            self.assertIn("earlier questions", self.refused("ask_host", question="hm?"))

    def test_cancelling(self):
        self.party()
        self.comes("Ana")
        self.assertIn("Guests don't know yet", self.ok("cancel_event", number=1))
        with self.as_("ct_ana"):
            self.assertIn("is cancelled", self.ok("invitation"))
            self.refused("rsvp", name="Ana", coming="yes")
        self.ok("approve_message", message=1)
        self.assertIn("is cancelled", self.outbox("ct_ana")[0][1])
        self.ok("delete_event", number=1, title="Garden party")
        self.assertEqual((self.outbox(), store.rows("SELECT * FROM guests")), ([], []))

    def test_messages_keep_to_catalex_limits(self):
        self.party(places=0)
        with store.change() as db:
            db.executemany("INSERT INTO guests(event,ref,name,state,since) VALUES(1,?,?,'going',0)", [(f"ct_{n}", f"G {n}") for n in range(120)])
        self.ok("write_message", text="Hello all")
        self.assertIn("the last one goes out around", self.ok("approve_message", message=1))
        times = sorted(r["at"] for r in store.rows("SELECT at FROM outbox"))
        for start in times:
            self.assertLessEqual(sum(start <= t < start + 3599 for t in times), 18)
            self.assertLessEqual(sum(start <= t < start + 86399 for t in times), 95)

    def test_a_guest_a_message_did_not_reach_is_shown(self):
        self.party(places=1)
        self.comes("Ana"), self.comes("Bo"), self.comes("Ana", "no")
        (store.HOME / "data/agent.json").write_text(json.dumps({"id": "AGENT123456", "channel": "C"}))
        with mock.patch.object(clock, "catalex", mock.Mock(side_effect=RuntimeError("CONTACT_UNKNOWN"))):
            for _ in range(clock.TRIES):
                clock.tick_home()
        self.assertIn("Didn't reach Bo: CONTACT_UNKNOWN", self.ok("headcount"))


if __name__ == "__main__":
    unittest.main()
