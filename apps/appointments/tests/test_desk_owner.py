from appointments import files
from datetime import timedelta

from appointments import settings
from tests.base import Case


class OwnerTests(Case):
    def ten(self, day="2027-01-08"):
        ids = []
        for n in range(10):
            customer = self.customer(f"ct_{n}", f"+155501001{n:02d}", f"P{n}")
            ids.append(self.book(customer, f"{day}T{9 + n // 2:02d}:{n % 2 * 30:02d}"))
        return ids

    def test_book_for_someone_new_without_a_question(self):
        made = self.desk.create("Ben Lim", "2027-01-05T10:00", phone="+15550100002", title="First visit", note="Bring forms")
        self.assertTrue(made["done"])
        self.assertEqual(made["cannot_be_told"], ["Ben Lim"], "he has never written")
        self.assertEqual(made["bookings"][0]["title"], "First visit")
        self.assertEqual(self.desk.bookings(query="0002")["bookings"][0]["name"], "Ben Lim")

    def test_customer_limits_do_not_apply(self):
        for start in ("2027-01-05T10:00", "2027-01-05T11:00", "2027-01-05T19:00", "2027-06-01T10:00", "2027-01-10T10:00"):
            self.assertTrue(self.desk.create("Ben", start, phone="+15550100002")["done"], start)

    def test_a_taken_time_needs_the_owners_word(self):
        self.desk.create("Asha", "2027-01-05T10:00")
        refused = self.desk.create("Ben", "2027-01-05T10:15")
        self.assertFalse(refused["done"])
        self.assertIn("2027-01-05T10:30:00+05:30", refused["free_times"])
        self.assertTrue(self.desk.create("Ben", "2027-01-05T10:15", overlap=True)["done"])

    def test_the_past_is_refused(self):
        with self.assertRaises(ValueError):
            self.desk.create("Ben", "2026-01-05T10:00")

    def test_move_a_day_of_ten_and_undo(self):
        self.ten()
        moved = self.desk.move_day("2027-01-08", "2027-01-11")
        self.assertEqual((moved["done"], len(moved["bookings"]), len(moved["being_told"])), (True, 10, 10))
        self.assertEqual(self.desk.bookings("2027-01-08")["bookings"], [])
        back = self.desk.undo()
        self.assertEqual(len(back["bookings"]), 10)
        self.assertEqual(back["being_told"], [], "nobody had been told, so there's nothing to say")
        self.assertEqual(len(self.desk.bookings("2027-01-08")["bookings"]), 10)

    def test_a_moved_day_fits_around_bookings_already_there(self):
        self.ten()
        self.desk.create("Zed", "2027-01-11T09:00")
        moved = self.desk.move_day("2027-01-08", "2027-01-11")
        starts = [b["start"] for b in self.desk.bookings("2027-01-11")["bookings"]]
        self.assertTrue(moved["done"], moved)
        self.assertEqual((len(starts), len(set(starts))), (11, 11))

    def test_a_day_without_room_moves_nobody(self):
        self.ten()
        self.desk.block("2027-01-11T11:00", "2027-01-11T17:00")
        refused = self.desk.move_day("2027-01-08", "2027-01-11")
        self.assertFalse(refused["done"])
        self.assertEqual(len(self.desk.bookings("2027-01-08")["bookings"]), 10)

    def test_two_bookings_can_swap(self):
        a, b = (self.desk.create(n, f"2027-01-05T{h}:00")["bookings"][0]["booking_id"] for n, h in (("A", 10), ("B", 11)))
        swapped = self.desk.move([{"booking_id": a, "start": "2027-01-05T11:00"}, {"booking_id": b, "start": "2027-01-05T10:00"}])
        self.assertTrue(swapped["done"], swapped)

    def test_one_clash_stops_the_whole_move(self):
        a, b = (self.desk.create(n, f"2027-01-05T{h}:00")["bookings"][0]["booking_id"] for n, h in (("A", 10), ("B", 11)))
        refused = self.desk.move([{"booking_id": a, "start": "2027-01-06T10:00"}, {"booking_id": b, "start": "2027-01-06T10:15"}])
        self.assertEqual(refused["problems"][0]["name"], "B")
        self.assertEqual(self.desk.bookings("2027-01-06")["bookings"], [])

    def test_edit_name_phone_title_note_and_length(self):
        booking = self.desk.create("Asha", "2027-01-05T10:00")["bookings"][0]["booking_id"]
        after = self.desk.edit(booking, name="Asha Rao", phone="+15550100001", title="Long visit", note="Ring first", minutes=60)["bookings"][0]
        self.assertEqual((after["name"], after["phone"], after["title"], after["note"], after["end"][11:16]),
                         ("Asha Rao", "+15550100001", "Long visit", "Ring first", "11:00"))
        self.assertEqual(self.desk.find_customers("rao")["customers"][0]["phone"], "+15550100001")

    def test_a_whatsapp_number_cannot_be_overwritten(self):
        booking = self.book(self.customer(), "2027-01-05T10:00")
        with self.assertRaises(ValueError):
            self.desk.edit(booking, phone="+15550100099")

    def test_a_booking_given_to_another_person_is_news_to_them(self):
        booking = self.book(self.customer(), "2027-01-05T10:00")
        ben = self.customer("ct_ben", "+15550100002", "Ben")
        self.desk.edit(booking, name="Ben", phone="+15550100002")
        self.assertEqual(self.desk.tell_first(ben), ["You have a new appointment on Tuesday 5 January at 10:00 am."])

    def test_cancel_many_restore_one(self):
        ids = self.ten()
        self.assertEqual(len(self.desk.cancel(ids)["being_told"]), 10)
        self.assertTrue(self.desk.restore(ids[0])["done"])
        self.assertEqual(len(self.desk.bookings("2027-01-08")["bookings"]), 1)
        self.assertEqual(len(self.desk.bookings("2027-01-08", cancelled=True)["bookings"]), 10)

    def test_undo_steps_back_in_order(self):
        booking = self.desk.create("Asha", "2027-01-05T10:00")["bookings"][0]["booking_id"]
        self.desk.move([{"booking_id": booking, "start": "2027-01-06T10:00"}])
        self.desk.undo()
        self.assertEqual(len(self.desk.bookings("2027-01-05")["bookings"]), 1)
        self.desk.undo()
        self.assertEqual(self.desk.bookings("2027-01-05")["bookings"], [])
        self.assertFalse(self.desk.undo()["done"])

    def test_undo_does_not_double_book(self):
        booking = self.book(self.customer(), "2027-01-05T10:00")
        self.desk.cancel([booking])
        self.book(self.customer("ct_ben", "+15550100002", "Ben"), "2027-01-05T10:00")
        self.assertFalse(self.desk.undo()["done"])

    def test_blocked_time_lists_bookings_and_stops_new_ones(self):
        self.book(self.customer(), "2027-01-05T10:00")
        blocked = self.desk.block("2027-01-05", "2027-01-05", "Holiday", bookings="keep")
        self.assertEqual([b["name"] for b in blocked["bookings_still_in_it"]], ["Asha"])
        self.assertEqual(self.desk.day_overview("2027-01-05")["free_times"], [])
        self.desk.unblock(blocked["blocked"]["booking_id"])
        self.assertTrue(self.desk.day_overview("2027-01-05")["free_times"])

    def test_new_hours_never_move_bookings(self):
        self.book(self.customer(), "2027-01-05T16:00")
        asked = self.desk.change_settings({"hours": "9:00-15:00"}, ask_first=True)
        self.assertEqual((asked["done"], len(asked["bookings_outside_hours"])), (False, 1))
        self.assertEqual(settings.load()["hours"], ["09:00", "17:00"])
        self.assertEqual(len(self.desk.change_settings({"hours": "9:00-15:00"})["bookings_outside_hours"]), 1)
        self.assertEqual(self.desk.bookings("2027-01-05")["bookings"][0]["start"][11:16], "16:00")
        self.desk.undo()
        self.assertEqual(settings.load()["hours"], ["09:00", "17:00"])

    def test_told_then_undone_is_told_again_once(self):
        asha = self.customer()
        booking = self.book(asha, "2027-01-05T10:00")
        self.desk.move([{"booking_id": booking, "start": "2027-01-06T10:00"}])
        self.assertEqual(self.desk.tell_first(asha), ["Your appointment on Tuesday 5 January at 10:00 am has been moved to Wednesday 6 January at 10:00 am."])
        self.desk.undo()
        self.assertEqual(self.desk.tell_first(asha), ["Your appointment on Wednesday 6 January at 10:00 am has been moved to Tuesday 5 January at 10:00 am."])
        self.assertEqual(self.desk.tell_first(asha), [])

    def test_past_changes_are_not_news(self):
        asha = self.customer()
        booking = self.book(asha, "2027-01-04T10:00")
        self.clock += timedelta(days=1)
        self.desk.cancel([booking])
        self.assertEqual(self.desk.tell_first(asha), [])

    def test_the_owner_can_go_past_the_daily_number(self):
        self.set(mode="per-day", per_day="1")
        self.book(self.customer(), "2027-01-05")
        self.assertTrue(self.desk.create("Ben", "2027-01-05")["done"])
        self.assertTrue(self.desk.move_day("2027-01-05", "2027-01-06")["done"])
        starts = [b["start"][11:16] for b in self.desk.bookings("2027-01-06")["bookings"]]
        self.assertEqual(starts, ["09:00", "09:05"])


class ReviewedCases(Case):
    """Each of these went wrong once."""

    def start(self, booking):
        return next(b for b in self.desk.bookings("2027-01-04", "2027-01-20", cancelled=True)["bookings"] if b["booking_id"] == booking)

    def test_a_long_booking_keeps_its_length_when_the_customer_moves_it(self):
        asha = self.customer()
        booking = self.desk.create("Asha", "2027-01-06T10:00", phone="+15550100001", minutes=120)["bookings"][0]["booking_id"]
        offer = self.desk.propose(asha, "move", "2027-01-07T10:00", booking)
        self.assertTrue(self.desk.confirm(asha, offer["proposal_id"])["done"])
        self.assertEqual(self.start(booking)["end"][11:16], "12:00")
        ben = self.customer("ct_ben", "+15550100002", "Ben")
        self.assertNotIn("proposal_id", self.desk.propose(ben, "book", "2027-01-07T10:30"))
        self.assertNotIn("proposal_id", self.desk.propose(asha, "move", "2027-01-07T16:00", booking), "it would end after closing")

    def test_a_refused_edit_changes_nothing(self):
        asha, ben = self.customer(), self.customer("ct_ben", "+15550100002", "Ben")
        booking = self.book(asha, "2027-01-06T10:00")
        self.book(ben, "2027-01-06T10:30")
        self.assertFalse(self.desk.edit(booking, phone="+15550100002", minutes=60)["done"])
        self.assertEqual(self.desk.move([{"booking_id": booking, "start": "2027-01-07T10:00"}])["being_told"], ["Asha"])

    def test_undo_leaves_what_the_customer_changed_since(self):
        asha = self.customer()
        booking = self.book(asha, "2027-01-06T10:00")
        self.desk.move([{"booking_id": booking, "start": "2027-01-07T10:00"}])
        offer = self.desk.propose(asha, "cancel", None, booking)
        self.desk.confirm(asha, offer["proposal_id"])
        self.assertFalse(self.desk.undo()["done"])
        self.assertEqual(self.start(booking)["status"], "cancelled")
        self.assertEqual(self.desk.tell_first(asha), [])

    def test_giving_a_booking_away_tells_both_people(self):
        asha, ben = self.customer(), self.customer("ct_ben", "+15550100002", "Ben")
        booking = self.book(asha, "2027-01-06T10:00")
        self.assertEqual(self.desk.edit(booking, phone="+15550100002")["being_told"], ["Asha", "Ben"])
        self.assertIn("cancelled", self.desk.tell_first(asha)[0])
        self.assertIn("new appointment", self.desk.tell_first(ben)[0])
        self.assertTrue(self.desk.undo()["done"])
        self.assertIn("back on", self.desk.tell_first(asha)[0])
        self.assertIn("cancelled", self.desk.tell_first(ben)[0])
        self.assertEqual([b["name"] for b in self.desk.bookings("2027-01-06")["bookings"]], ["Asha"])

    def test_a_day_takes_exactly_its_limit(self):
        self.set(mode="times")
        for n in range(2):
            self.desk.create(f"T{n}", f"2027-01-06T1{n}:00")
        self.set(mode="per-day", per_day=120, hours="9:00-17:00")
        for n in range(118):
            person = self.customer(f"ct_{n}", f"+1555010{n:04d}", f"P{n}")
            self.assertIn("proposal_id", offer := self.desk.propose(person, "book", "2027-01-06"), n)
            self.desk.confirm(person, offer["proposal_id"])
        self.assertNotIn("proposal_id", self.desk.propose(self.customer("ct_x", "+15550109999", "X"), "book", "2027-01-06"))

    def test_a_day_booking_can_be_changed_until_closing(self):
        self.set(mode="per-day")
        asha = self.customer()
        self.clock = self.clock.replace(hour=16, minute=56)
        booking = self.book(asha, "2027-01-04")
        self.assertIn("proposal_id", self.desk.propose(asha, "cancel", None, booking))

    def test_the_same_day_written_in_another_timezone_is_no_news(self):
        self.set(mode="per-day")
        booking = self.book(self.customer(), "2027-01-06")
        from datetime import datetime
        from zoneinfo import ZoneInfo
        saved = files.read(self.home / "data/bookings.json", {})
        for key in ("start", "end"):
            saved[booking][key] = datetime.fromisoformat(saved[booking][key]).astimezone(ZoneInfo("America/New_York")).isoformat()
        files.write(self.home / "data/bookings.json", saved)
        self.assertEqual(self.desk.tell_first(self.customer()), [])
