import threading
from datetime import datetime, timedelta
from unittest.mock import patch
from zoneinfo import ZoneInfo

from appointments.desk import Denied, Desk
from appointments.store import Conflict, FileStore
from tests.base import Case


class CustomerTests(Case):
    def test_book_move_and_cancel(self):
        asha = self.customer()
        booking = self.book(asha, "2027-01-05T10:00")
        self.assertEqual(self.desk.my_bookings(asha)[0]["when"], "Tuesday 5 January at 10:00 am")
        saved = self.read("bookings.json")[booking]
        self.assertEqual((saved["phone"], saved["name"], saved["by"]), ("+15550100001", "Asha", "customer"))
        offer = self.desk.propose(asha, "move", "2027-01-06T11:00", booking)
        self.assertTrue(self.desk.confirm(asha, offer["proposal_id"])["done"])
        self.assertEqual(self.desk.my_bookings(asha)[0]["when"], "Wednesday 6 January at 11:00 am")
        offer = self.desk.propose(asha, "cancel", booking_id=booking)
        self.assertNotIn("warning", offer["ask_customer_to_confirm"])
        self.assertEqual(self.desk.confirm(asha, offer["proposal_id"])["booking"]["status"], "cancelled")
        self.assertEqual(self.desk.tell_first(asha), [], "their own changes aren't news")

    def test_nothing_is_saved_before_the_yes(self):
        asha = self.customer()
        self.desk.propose(asha, "book", "2027-01-05T10:00")
        self.assertEqual(self.desk.my_bookings(asha), [])

    def test_a_name_is_needed_first(self):
        someone = self.desk.people.identify("ct_new", {"phone": "+15550100009", "short_name": "Nia"})
        refused = self.desk.propose(someone, "book", "2027-01-05T10:00")
        self.assertEqual((refused["done"], refused["suggested_name"]), (False, "Nia"))

    def test_saying_yes_twice_books_once(self):
        asha = self.customer()
        offer = self.desk.propose(asha, "book", "2027-01-05T10:00")
        first, second = (self.desk.confirm(asha, offer["proposal_id"]) for _ in range(2))
        self.assertEqual(first, second)
        self.assertEqual(len(self.read("bookings.json")), 1)

    def test_a_slow_yes_works_for_30_minutes_and_after_a_restart(self):
        asha = self.customer()
        offer = self.desk.propose(asha, "book", "2027-01-05T10:00")
        late = self.desk.propose(asha, "book", "2027-01-06T10:00")
        self.clock += timedelta(minutes=29)
        self.assertTrue(Desk(now=lambda: self.clock).confirm(asha, offer["proposal_id"])["done"])
        self.clock += timedelta(minutes=2)
        self.assertFalse(self.desk.confirm(asha, late["proposal_id"])["done"])

    def test_the_last_time_goes_to_one_person(self):
        asha, ben = self.customer(), self.customer("ct_ben", "+15550100002", "Ben")
        offers = [(c, self.desk.propose(c, "book", "2027-01-05T10:00")["proposal_id"]) for c in (asha, ben)]
        results = []
        threads = [threading.Thread(target=lambda c=c, p=p: results.append(Desk(now=lambda: self.clock).confirm(c, p))) for c, p in offers]
        [t.start() for t in threads]
        [t.join() for t in threads]
        self.assertEqual(sorted(r["done"] for r in results), [False, True])
        self.assertTrue(next(r for r in results if not r["done"])["alternatives"])

    def test_customers_cannot_see_or_touch_each_other(self):
        asha, ben = self.customer(), self.customer("ct_ben", "+15550100002", "Ben")
        booking = self.book(asha, "2027-01-05T10:00")
        offer = self.desk.propose(asha, "cancel", booking_id=booking)
        self.assertEqual(self.desk.my_bookings(ben), [])
        for action in ("move", "cancel"):
            with self.assertRaises(Denied):
                self.desk.propose(ben, action, "2027-01-06T10:00", booking)
        self.assertFalse(self.desk.confirm(ben, offer["proposal_id"])["done"])

    def test_refusals(self):
        self.set(breaks="13:00-14:00")
        asha = self.customer()
        self.book(asha, "2027-01-05T10:00")
        for start, words in [("2027-01-05T15:00", "already have a booking that day"), ("2027-01-06T13:00", "outside opening hours"),
                             ("2027-01-10T10:00", "outside opening hours"), ("2027-01-06T10:10", "not available"), ("2027-01-03T10:00", "in the past"),
                             ("2027-03-01T10:00", "14 days ahead")]:
            with self.subTest(start=start):
                refused = self.desk.propose(asha, "book", start)
                self.assertFalse(refused["done"])
                self.assertIn(words, refused["reason"])

    def test_someone_elses_time_is_only_not_available(self):
        self.book(self.customer(), "2027-01-05T10:00")
        seen = self.desk.free_times(self.customer("ct_ben", "+15550100002", "Ben"), near="2027-01-05T10:00")
        self.assertEqual(seen["requested_time"], "not available")
        self.assertEqual(len(seen["free_times"]), 3)
        self.assertNotIn("Asha", str(seen))

    def test_weekly_limit(self):
        asha = self.customer()
        for day in (5, 6, 7):
            self.book(asha, f"2027-01-{day:02d}T10:00")
        self.assertIn("3 bookings within 7 days", self.desk.propose(asha, "book", "2027-01-08T10:00")["reason"])
        self.book(asha, "2027-01-12T10:00")

    def test_late_changes_and_missed_bookings(self):
        asha = self.customer()
        first = self.book(asha, "2027-01-04T15:00")
        self.assertIn("too late to move", self.desk.propose(asha, "move", "2027-01-06T10:00", first)["reason"])
        offer = self.desk.propose(asha, "cancel", booking_id=first)
        self.assertIn("warning", offer["ask_customer_to_confirm"])
        self.desk.confirm(asha, offer["proposal_id"])
        second = self.book(asha, "2027-01-05T10:00")
        self.clock += timedelta(days=1, hours=4)
        self.desk.missed(second)
        self.assertIn("missed", self.desk.propose(asha, "book", "2027-01-07T10:00")["reason"])
        self.desk.missed(second, False)
        self.book(asha, "2027-01-07T10:00")

    def test_a_started_booking_cannot_change(self):
        asha = self.customer()
        booking = self.book(asha, "2027-01-04T10:00")
        self.clock += timedelta(hours=3)
        self.assertIn("already started", self.desk.propose(asha, "cancel", booking_id=booking)["reason"])

    def test_checking_too_often_stops(self):
        asha = self.customer()
        for _ in range(25):
            self.desk.free_times(asha, "2027-01-05")
        self.assertIn("many times", self.desk.free_times(asha, "2027-01-05")["reason"])

    def test_gap_between_bookings(self):
        self.set(gap="10")
        self.book(self.customer(), "2027-01-05T09:40")
        self.assertEqual([t[11:16] for t in self.desk.day_overview("2027-01-05")["free_times"]][:2], ["09:00", "10:20"])

    def test_a_save_that_cannot_be_confirmed_is_never_called_done(self):
        asha = self.customer()
        offer = self.desk.propose(asha, "book", "2027-01-05T10:00")
        with patch.object(FileStore, "insert"), self.assertRaises(Conflict):
            self.desk.confirm(asha, offer["proposal_id"])

    def test_per_day_mode_shows_days_not_times(self):
        self.set(mode="per-day", per_day="2")
        people = [self.customer(f"ct_{i}", f"+1555010000{i}", f"P{i}") for i in range(1, 4)]
        for person in people[:2]:
            self.book(person, "2027-01-05")
        self.assertEqual(self.desk.my_bookings(people[0])[0]["when"], "Tuesday 5 January")
        self.assertNotIn("start", self.desk.my_bookings(people[0])[0])
        seen = self.desk.free_times(people[2], "2027-01-05")
        self.assertEqual((seen["has_room"], "2027-01-06" in seen["alternatives"]), (False, True))
        self.assertIn("No room", self.desk.propose(people[2], "book", "2027-01-05")["reason"])
        starts = [b["start"][11:16] for b in self.desk.bookings("2027-01-05")["bookings"]]
        self.assertEqual(starts, ["09:00", "09:05"], "the owner's calendar gets a queue")


class PeopleTests(Case):
    def test_the_owner_books_by_phone_and_the_person_sees_it_later(self):
        self.desk.create("Asha", "2027-01-05T10:00", phone="+1 (555) 010-0001")
        asha = self.desk.people.identify("ct_asha", {"phone": "+15550100001"})
        self.assertEqual(self.desk.tell_first(asha), ["You have a new appointment on Tuesday 5 January at 10:00 am."])
        self.assertEqual(self.desk.tell_first(asha), [])
        self.assertEqual(len(self.desk.my_bookings(asha)), 1)

    def test_one_person_seen_twice_becomes_one(self):
        early = self.desk.people.identify("ct_asha", {})
        self.desk.set_my_name(early, "Asha")
        self.book(early, "2027-01-05T10:00")
        self.desk.create("Asha R", "2027-01-06T10:00", phone="+15550100001")
        now = self.desk.people.identify("ct_asha", {"phone": "+15550100001"})
        self.assertEqual(len(self.desk.my_bookings(now)), 2)
        self.assertEqual(len(self.desk.find_customers("asha")["customers"]), 1)

    def test_a_chat_with_a_new_number_is_a_new_person(self):
        asha = self.customer()
        self.book(asha, "2027-01-05T10:00")
        other = self.desk.people.identify("ct_asha", {"phone": "+15550100077"})
        self.assertEqual(self.desk.my_bookings(other), [])

    def test_bad_identity_is_refused(self):
        for ref in ("", None, "../x", "a b"):
            with self.subTest(ref=ref), self.assertRaises(ValueError):
                self.desk.people.identify(ref, {})


class ClockChangeTests(Case):
    zone = ZoneInfo("America/New_York")
    business = {"name": "S", "timezone": "America/New_York", "days": "daily"}

    def test_nine_stays_nine_when_clocks_change(self):
        self.clock = datetime(2027, 3, 12, 8, tzinfo=self.zone)
        asha = self.customer()
        for day in (13, 15):
            booking = self.book(asha, f"2027-03-{day}T09:00")
            self.assertEqual(self.read("bookings.json")[booking]["start"][11:16], "09:00")
        self.assertEqual({b["when"][-10:] for b in self.desk.my_bookings(asha)}, {"at 9:00 am"})

    def test_a_time_that_does_not_exist_is_refused(self):
        self.clock = datetime(2027, 3, 12, 8, tzinfo=self.zone)
        with self.assertRaises(ValueError):
            self.desk.create("Asha", "2027-03-14T02:30")
