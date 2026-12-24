"""Whole days at a busy practice, with the settings a new install has."""
import json
import os
import random
import subprocess
import sys
from datetime import timedelta
from pathlib import Path

from appointments import files, notify
from appointments.desk import Desk
from appointments.notify import Notifier
from tests.base import Case
from tests.test_notify import FakeCatalex

APP = Path(__file__).resolve().parents[1]
RACER = """
import sys
sys.path.insert(0, sys.argv[1])
from datetime import datetime
from appointments.desk import Desk
desk = Desk(now=lambda: datetime.fromisoformat("2027-01-04T08:00+05:30"))
print("ready", flush=True)
sys.stdin.readline()
print(desk.confirm(sys.argv[2], sys.argv[3])["done"])
"""


class Practice(Case):
    business = {"name": "Lakeside Clinic", "timezone": "Asia/Kolkata", "days": "mon-sat"}

    def setUp(self):
        super().setUp()
        files.write(self.home / "data/install.json", {"owner_agent": "o", "customer_agent": "c"})

    def person(self, n):
        return self.customer(f"ct_{n}", f"+15550102{n:03d}", f"P{n}")

    def active(self):
        return [b for b in (self.read("bookings.json") or {}).values() if b["kind"] == "booking" and b["status"] == "confirmed"]

    def assertSound(self):
        spans = sorted((b["start"], b["end"], b["name"]) for b in self.active())
        for a, b in zip(spans, spans[1:]):
            self.assertLessEqual(a[1], b[0], f"{a} overlaps {b}")

    def test_eight_people_confirm_the_same_time_at_once(self):
        people = [self.person(n) for n in range(8)]
        offers = [self.desk.propose(p, "book", "2027-01-05T10:00")["proposal_id"] for p in people]
        racers = [subprocess.Popen([sys.executable, "-c", RACER, str(APP), p, o], stdin=subprocess.PIPE, stdout=subprocess.PIPE, text=True, env=os.environ) for p, o in zip(people, offers)]
        for r in racers:
            r.stdout.readline()
        for r in racers:
            r.stdin.write("go\n")
            r.stdin.flush()
        self.assertEqual(sorted(r.communicate()[0].strip() for r in racers), ["False"] * 7 + ["True"])
        self.assertEqual(len(self.active()), 1)

    def test_one_upcoming_booking_and_the_past_does_not_count(self):
        asha = self.person(1)
        first = self.book(asha, "2027-01-04T10:00")
        refused = self.desk.propose(asha, "book", "2027-01-06T10:00")
        self.assertIn("already have an upcoming booking", refused["reason"])
        self.assertEqual(refused["upcoming"][0]["booking_id"], first)
        self.assertEqual(self.desk.free_times(asha, day="2027-01-06")["most_bookings_reached"][0]["booking_id"], first)
        self.assertNotIn("most_bookings_reached", self.desk.free_times(self.person(2), day="2027-01-06"))
        self.clock += timedelta(hours=3)
        self.book(asha, "2027-01-06T10:00")
        self.assertFalse(self.desk.propose(asha, "book", "2027-01-07T10:00")["done"])
        self.set(max_upcoming="2")
        self.book(asha, "2027-01-07T10:00")
        self.assertIn("2 upcoming bookings", self.desk.propose(asha, "book", "2027-01-08T10:00")["reason"])

    def test_two_offers_still_make_one_booking(self):
        asha = self.person(1)
        offers = [self.desk.propose(asha, "book", f"2027-01-0{d}T10:00")["proposal_id"] for d in (5, 6)]
        self.assertEqual([self.desk.confirm(asha, o)["done"] for o in offers], [True, False])

    def test_the_owner_may_go_over_a_customers_limit(self):
        self.book(self.person(1), "2027-01-05T10:00")
        made = self.desk.create("P1", "2027-01-07T10:00", phone="+15550102001")
        self.assertEqual((made["done"], made["they_also_have"]), (True, ["Tuesday 5 January at 10:00 am"]))

    def test_how_far_ahead_can_be_extended(self):
        asha = self.person(1)
        self.assertIn("14 days ahead", self.desk.propose(asha, "book", "2027-01-26T10:00")["reason"])
        self.set(days_ahead="4 weeks")
        self.book(asha, "2027-01-26T10:00")

    def test_a_time_the_doctor_cannot_make(self):
        booked = [self.book(self.person(n), f"2027-01-04T{t}") for n, t in enumerate(("11:00", "11:30", "12:00", "14:00"))]
        self.book(self.person(9), "2027-01-04T13:00")
        result = self.desk.block("2027-01-04T11:00", "2027-01-04T12:30", "Surgery")
        self.assertEqual([b["when"] for b in result["rescheduled"]], [f"Monday 4 January at {t} pm" for t in ("12:30", "1:30", "2:30")])
        self.assertEqual((result["bookings_still_in_it"], result["being_told"]), ([], ["P0", "P1", "P2"]))
        self.assertSound()
        self.assertEqual(len(self.active()), 5)
        first = self.person(0)
        self.assertIn("moved to Monday 4 January at 12:30 pm", self.desk.tell_first(first)[0])
        # It's within 12 hours, but the business chose this time, so they may change it.
        offer = self.desk.propose(first, "move", "2027-01-05T09:00", booked[0])
        self.assertTrue(self.desk.confirm(first, offer["proposal_id"])["done"])
        self.assertIn("too late to move", self.desk.propose(self.person(3), "move", "2027-01-05T10:00", booked[3])["reason"])

    def test_undo_brings_everyone_back(self):
        booked = [self.book(self.person(n), f"2027-01-05T1{n}:00") for n in range(3)]
        before = {b["id"]: b["start"] for b in self.active()}
        self.desk.block("2027-01-05", "2027-01-05")
        self.assertNotEqual({b["id"]: b["start"] for b in self.active()}, before)
        self.assertTrue(self.desk.undo()["done"])
        self.assertEqual({b["id"]: b["start"] for b in self.active()}, before)
        self.assertEqual([self.desk.tell_first(self.person(n)) for n in range(3)], [[], [], []], "nobody had heard, so there's no news")
        self.assertEqual(len(booked), 3)

    def test_a_long_closure_moves_people_after_it(self):
        self.book(self.person(1), "2027-01-05T10:00")
        moved = self.desk.block("2027-01-05", "2027-02-05", "Leave")["rescheduled"]
        self.assertEqual(moved[0]["when"], "Saturday 6 February at 9:00 am")

    def test_closing_can_keep_or_cancel_instead(self):
        self.book(self.person(1), "2027-01-05T10:00")
        self.assertEqual(len(self.desk.block("2027-01-05T09:00", "2027-01-05T10:30", bookings="keep")["bookings_still_in_it"]), 1)
        self.assertEqual(self.desk.block("2027-01-05T10:00", "2027-01-05T12:00", bookings="cancel")["cancelled"][0]["status"], "cancelled")
        self.assertIn("cancelled", self.desk.tell_first(self.person(1))[0])
        self.book(self.person(1), "2027-01-06T10:00")

    def test_next_free_never_swaps_people_onto_given_up_times(self):
        ids = [self.book(self.person(n), f"2027-01-05T{t}") for n, t in enumerate(("10:00", "10:30"))]
        moved = self.desk.move_to_next_free(ids)["bookings"]
        self.assertEqual([b["when"][-8:] for b in moved], ["11:00 am", "11:30 am"])

    def test_a_day_count_practice_moves_people_to_the_next_day(self):
        self.set(mode="per-day", per_day="2")
        for n in range(2):
            self.book(self.person(n), "2027-01-05")
        self.book(self.person(5), "2027-01-06")
        moved = self.desk.block("2027-01-05", "2027-01-05")["rescheduled"]
        self.assertEqual([b["when"] for b in moved], ["Wednesday 6 January", "Thursday 7 January"])

    def test_a_reason_is_kept_for_the_owner_only_as_text(self):
        asha = self.person(1)
        offer = self.desk.propose(asha, "book", "2027-01-05T10:00", reason="sore   throat")
        self.desk.confirm(asha, offer["proposal_id"])
        self.assertEqual(self.desk.bookings("2027-01-05")["bookings"][0]["title"], "sore throat")
        with self.assertRaises(ValueError):
            self.desk.propose(asha, "book", "2027-01-05T10:00", reason="x" * 200)

    def test_the_agent_is_reminded_of_a_missing_reason(self):
        self.set(ask_reason="yes")
        offer = self.desk.propose(self.person(1), "book", "2027-01-05T10:00")
        self.assertIn("prepare it again with reason", offer["needs_their_yes_to"]["reason"])
        offer = self.desk.propose(self.person(1), "book", "2027-01-05T10:00", reason="cough")
        self.assertNotIn("reason", offer["needs_their_yes_to"])

    def test_reminders_once_and_only_when_useful(self):
        catalex = FakeCatalex()
        notifier = Notifier(self.desk, catalex)
        self.book(self.person(1), "2027-01-06T10:00")   # in two days
        self.book(self.person(2), "2027-01-04T15:00")   # today: they just booked it
        moved = self.book(self.person(3), "2027-01-07T12:00")

        def run(hours):
            for _ in range(hours * 6):
                notifier.step()
                self.clock += timedelta(minutes=10)
        run(24)
        self.assertEqual(catalex.delegations, {})
        run(4)
        sent = list(catalex.delegations.values())
        self.assertEqual([to for to, _ in sent], ["ct_1"])
        self.assertIn("Wednesday 6 January at 10:00 am", sent[0][1])
        self.assertEqual(notify.recent()[0]["about"], "a reminder")
        # Told about a change inside the reminder time: that message is enough.
        self.clock = self.clock.replace(day=6, hour=13)
        self.desk.move([{"booking_id": moved, "start": "2027-01-07T11:00"}])
        run(12)
        self.assertEqual([to for to, _ in catalex.delegations.values()], ["ct_1", "ct_3"])
        self.set(reminder_hours="0")

    def test_a_failed_reminder_is_reported_once(self):
        catalex = FakeCatalex()
        catalex.refuse, catalex.direct_outcome = {"ct_1": "DELEGATE_NOT_ALLOWED"}, {"status": "failed"}
        self.book(self.person(1), "2027-01-06T10:00")
        self.clock += timedelta(days=1, hours=3)
        for _ in range(60):
            Notifier(self.desk, catalex).step()
            self.clock += timedelta(seconds=20)
        self.assertEqual((len(catalex.direct), notify.unreported_failures(), notify.unreported_failures()), (1, ["P1"], []))

    def test_undo_never_puts_two_people_in_one_time(self):
        a, b = (self.book(self.person(n), f"2027-01-06T{t}") for n, t in ((1, "10:00"), (2, "10:30")))
        self.desk.move_to_next_free([a, b])
        offer = self.desk.propose(self.person(1), "move", "2027-01-06T10:30", a)
        self.assertTrue(self.desk.confirm(self.person(1), offer["proposal_id"])["done"])
        self.assertFalse(self.desk.undo()["done"])
        self.assertSound()

    def test_undo_never_moves_anyone_into_the_past(self):
        self.book(self.person(1), "2027-01-04T11:00")
        self.desk.block("2027-01-04T11:00", "2027-01-04T12:30")
        self.clock = self.clock.replace(hour=12)
        self.assertEqual(self.desk.undo()["left_as_they_are"], ["P1"])
        self.assertIn("T12:30", self.active()[0]["start"])

    def test_a_reason_never_reaches_another_customer(self):
        asha, ben = self.person(1), self.person(2)
        offer = self.desk.propose(asha, "book", "2027-01-05T10:00", reason="private matter\x1b[2J")
        booking = self.desk.confirm(asha, offer["proposal_id"])["booking"]
        self.assertEqual(booking["title"], "private matter[2J")
        self.desk.edit(booking["booking_id"], phone="+15550102002")
        self.assertNotIn("private", str(self.desk.my_bookings(ben)))

    def test_a_waiting_message_is_dropped_when_the_booking_changes(self):
        catalex = FakeCatalex()
        notifier, asha = Notifier(self.desk, catalex), self.person(1)
        booking = self.book(asha, "2027-01-06T10:00")
        self.clock += timedelta(days=1, hours=3)

        def steps(count):
            for _ in range(count):
                notifier.step()
                self.clock += timedelta(seconds=20)
        catalex.refuse = {"ct_1": "CONNECTION_FAILED"}
        steps(5)
        self.desk.cancel([booking])
        catalex.refuse = {}
        steps(8)
        self.assertEqual(len(catalex.delegations), 1)
        self.assertIn("has been cancelled", next(iter(catalex.delegations.values()))[1])

    def test_day_bookings_really_move(self):
        self.set(mode="per-day")
        booking = self.book(self.person(1), "2027-01-05")
        self.assertEqual(self.desk.move_to_next_free([booking])["bookings"][0]["when"], "Wednesday 6 January")

    def test_closing_the_rest_of_today_in_a_day_count_practice(self):
        self.set(mode="per-day")
        self.book(self.person(1), "2027-01-04")
        self.clock = self.clock.replace(hour=12)
        self.assertEqual([b["when"] for b in self.desk.block("2027-01-04T12:00", "2027-01-04T17:00")["rescheduled"]], ["Tuesday 5 January"])
        self.assertIn("No room", self.desk.propose(self.person(2), "book", "2027-01-04")["reason"])

    def test_two_bookings_of_one_person_go_to_two_days(self):
        self.set(max_upcoming="2")
        for day in (5, 6):
            self.book(self.person(1), f"2027-01-0{day}T10:00")
        moved = self.desk.block("2027-01-05", "2027-01-06")["rescheduled"]
        self.assertEqual([b["when"][:18] for b in moved], ["Thursday 7 January", "Friday 8 January a"])

    def test_short_notice_ends_with_a_later_time(self):
        booking = self.book(self.person(1), "2027-01-05T10:00")
        for day in (6, 15):
            self.desk.move([{"booking_id": booking, "start": f"2027-01-{day:02d}T10:00"}])
        self.clock = self.clock.replace(day=15, hour=9)
        self.assertIn("too late to move", self.desk.propose(self.person(1), "move", "2027-01-16T10:00", booking)["reason"])

    def test_a_long_random_month_keeps_every_rule(self):
        for seed in range(4):
            with self.subTest(seed=seed):
                self.setUp()
                dice, people = random.Random(seed), [self.person(n) for n in range(12)]
                for _ in range(160):
                    self.clock += timedelta(hours=dice.choice((0, 0, 1, 5)))
                    who, desk = dice.choice(people), Desk(now=lambda: self.clock)
                    day = self.clock.date() + timedelta(days=dice.randint(0, 9))
                    at = f"{day}T{dice.randint(9, 16):02d}:{dice.choice(('00', '30'))}"
                    mine = [b for b in desk.my_bookings(who) if b["status"] == "confirmed"]
                    action = dice.choice(("book", "book", "book", "move", "cancel", "close", "undo", "next"))
                    if action == "close":
                        start = self.clock.replace(year=day.year, month=day.month, day=day.day, hour=dice.randint(9, 15), minute=0)
                        if start > self.clock:
                            desk.block(start.isoformat(), (start + timedelta(hours=2)).isoformat())
                    elif action == "undo":
                        desk.undo()
                    elif action == "next" and self.active():
                        desk.move_to_next_free([dice.choice(self.active())["id"]])
                    elif action == "book" or (mine and action in ("move", "cancel")):
                        offer = desk.propose(who, action, None if action == "cancel" else at, None if action == "book" else mine[-1]["booking_id"])
                        if "proposal_id" in offer:
                            desk.confirm(who, offer["proposal_id"])
                    self.assertSoundWithBlocks()
                known = Desk(now=lambda: self.clock)
                for person in people:
                    known.tell_first(person)
                    self.assertEqual(known.tell_first(person), [])

    def assertSoundWithBlocks(self):
        saved = [b for b in (self.read("bookings.json") or {}).values() if b["status"] == "confirmed"]
        bookings = sorted((b["start"], b["end"], b["customer"]) for b in saved if b["kind"] == "booking")
        for a, b in zip(bookings, bookings[1:]):
            self.assertLessEqual(a[1], b[0])
        ahead = [c for start, _, c in bookings if start > self.clock.isoformat()]
        self.assertEqual(len(ahead), len(set(ahead)), "one upcoming booking each")
        for block in (b for b in saved if b["kind"] == "block"):
            for start, end, _ in bookings:
                if start > self.clock.isoformat():
                    self.assertFalse(start < block["end"] and end > block["start"], "nobody is left in closed time")


class CommandTests(Case):
    def test_the_command_runs_the_day(self):
        from datetime import datetime
        day = (datetime.now().astimezone() + timedelta(days=2)).date()
        self.set(days="daily", timezone="UTC")
        run = lambda *w: subprocess.run([sys.executable, str(APP / "main.py"), *w], capture_output=True, text=True, stdin=subprocess.DEVNULL, env=os.environ | {"PATH": "/usr/bin:/bin"})
        made = run("book", "Asha", f"{day} 10:00", "--phone", "+15550100200", "--title", "Checkup")
        self.assertEqual(made.returncode, 0, made.stdout + made.stderr)
        self.assertIn("never written", made.stdout)
        ident = made.stdout.splitlines()[0].split()[-1]
        self.assertIn("already taken", run("book", "Ben", f"{day} 10:00").stdout)
        self.assertIn("11:00 am", run("move", ident, f"{day} 11:00").stdout)
        self.assertIn("11:30 am", run("move", ident).stdout)
        self.assertIn("12:00 pm", run("close", f"{day} 11:00", f"{day} 12:00").stdout)
        self.assertIn("Undone", run("undo").stdout)
        self.assertIn("11:30 am  Asha  Checkup", run("bookings", "--find", "asha").stdout)
        self.assertEqual(json.loads(run("cancel", ident, "--json").stdout)["bookings"][0]["status"], "cancelled")
        self.assertEqual(run("cancel", "nothing").returncode, 1)
