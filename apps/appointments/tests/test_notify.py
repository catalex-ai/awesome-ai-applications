from datetime import timedelta

from appointments import files, notify
from appointments.catalex import CatalexError
from appointments.notify import Notifier
from tests.base import Case


class FakeCatalex:
    """Accepts like CatalEx does: the same key is one message, however often it is sent."""

    def __init__(self):
        self.delegations, self.direct, self.refuse, self.outcome, self.crash = {}, {}, {}, {"status": "turn_done", "messages_sent": 1}, 0
        self.direct_outcome = {"status": "delivered"}

    def __call__(self, *words):
        options = dict(zip(words[2:], words[3:]))
        if words[:2] == ("delegations", "send"):
            if options["--to"] in self.refuse:
                raise CatalexError(self.refuse[options["--to"]], "refused")
            self.delegations[options["--idempotency-key"]] = (options["--to"], options["--text"])
            if self.crash:
                self.crash -= 1
                raise KeyboardInterrupt
            return {"delegation_id": options["--idempotency-key"], "status": "queued"}
        if words[:2] == ("delegations", "status"):
            return self.outcome
        if words[:2] == ("messages", "send"):
            self.direct[options["--idempotency-key"]] = (options["--to"], options["--text"])
        return {"send_id": "s1"} | self.direct_outcome


class NotifyTests(Case):
    def setUp(self):
        super().setUp()
        files.write(self.home / "data" / "install.json", {"owner_agent": "o", "customer_agent": "c"})
        self.catalex = FakeCatalex()
        self.notifier = Notifier(self.desk, self.catalex)

    def rounds(self, count=30):
        for _ in range(count):
            self.notifier.step()
            self.clock += timedelta(seconds=5)

    def ten(self):
        return [self.book(self.customer(f"ct_{n}", f"+155501001{n:02d}", f"P{n}"), f"2027-01-08T{9 + n // 2:02d}:{n % 2 * 30:02d}") for n in range(10)]

    def told(self):
        return [to for to, _ in self.catalex.delegations.values()]

    def test_ten_people_are_each_told_once(self):
        self.ten()
        self.desk.move_day("2027-01-08", "2027-01-11")
        self.rounds()
        self.assertEqual(sorted(self.told()), [f"ct_{n}" for n in range(10)])
        self.assertEqual({m["result"] for m in notify.recent()}, {"told"})
        self.assertIn("moved to Monday 11 January at 9:00 am", self.catalex.delegations[next(iter(self.catalex.delegations))][1])
        self.assertEqual(self.desk.tell_first(self.customer("ct_0", "+15550100100", "P0")), [], "they already heard")

    def test_customers_own_bookings_send_nothing(self):
        self.ten()
        self.rounds(5)
        self.assertEqual(self.catalex.delegations, {})

    def test_several_changes_for_one_person_are_one_message(self):
        asha = self.customer()
        ids = [self.book(asha, f"2027-01-0{d}T10:00") for d in (5, 6)]
        self.desk.cancel(ids)
        self.rounds()
        self.assertEqual(len(self.catalex.delegations), 1)
        self.assertEqual(next(iter(self.catalex.delegations.values()))[1].count("has been cancelled"), 2)

    def test_a_quick_correction_sends_only_the_final_news(self):
        booking = self.book(self.customer(), "2027-01-05T10:00")
        self.desk.move([{"booking_id": booking, "start": "2027-01-06T10:00"}])
        self.notifier.step()
        self.clock += timedelta(seconds=5)
        self.desk.move([{"booking_id": booking, "start": "2027-01-06T11:00"}])
        self.rounds()
        self.assertEqual(len(self.catalex.delegations), 1)
        self.assertIn("11:00 am", next(iter(self.catalex.delegations.values()))[1])

    def test_a_change_taken_back_in_time_sends_nothing(self):
        booking = self.book(self.customer(), "2027-01-05T10:00")
        self.desk.cancel([booking])
        self.notifier.step()
        self.desk.undo()
        self.rounds()
        self.assertEqual(self.catalex.delegations, {})
        self.assertEqual(notify.recent(), [])

    def test_undo_after_telling_tells_again_and_so_does_repeating(self):
        booking = self.book(self.customer(), "2027-01-05T10:00")
        for change in (lambda: self.desk.cancel([booking]), self.desk.undo, lambda: self.desk.cancel([booking])):
            change()
            self.rounds(8)
        self.assertEqual(len(self.catalex.delegations), 3)

    def test_a_crash_between_sending_and_saving_tells_nobody_twice(self):
        self.ten()
        self.desk.move_day("2027-01-08", "2027-01-11")
        self.catalex.crash = 1
        with self.assertRaises(KeyboardInterrupt):
            self.rounds()
        self.notifier = Notifier(self.desk, self.catalex)
        self.rounds()
        self.assertEqual(sorted(self.told()), [f"ct_{n}" for n in range(10)])
        self.assertEqual({m["result"] for m in notify.recent()}, {"told"})

    def test_a_refused_message_is_sent_directly_instead(self):
        self.ten()
        self.catalex.refuse = {"ct_3": "DELEGATE_NO_CONVERSATION"}
        self.desk.move_day("2027-01-08", "2027-01-11")
        self.rounds()
        self.assertEqual(len(self.told()), 9)
        self.assertEqual([to for to, _ in self.catalex.direct.values()], ["ct_3"])
        self.assertEqual({m["result"] for m in notify.recent()}, {"told"})

    def test_a_turn_that_wrote_nothing_is_sent_directly(self):
        booking = self.book(self.customer(), "2027-01-05T10:00")
        self.catalex.outcome = {"status": "turn_done", "messages_sent": 0}
        self.desk.cancel([booking])
        self.rounds()
        self.assertEqual(len(self.catalex.direct), 1)

    def test_failure_reaches_the_owner_once_and_stays_news(self):
        asha = self.customer()
        booking = self.book(asha, "2027-01-05T10:00")
        self.catalex.refuse = {"ct_asha": "DELEGATE_NO_CONVERSATION"}
        self.catalex.direct_outcome = {"status": "failed", "code": "DELIVERY_RESTRICTED"}
        self.desk.cancel([booking])
        self.rounds()
        self.assertEqual(notify.recent()[0]["result"], "not told")
        self.assertEqual(len(self.catalex.direct), 1, "no endless retry")
        self.assertEqual((notify.unreported_failures(), notify.unreported_failures()), (["Asha"], []))
        self.assertEqual(self.desk.tell_first(asha), ["Your appointment on Tuesday 5 January at 10:00 am has been cancelled."])

    def test_catalex_being_off_for_a_while_is_retried(self):
        booking = self.book(self.customer(), "2027-01-05T10:00")
        self.catalex.refuse = {"ct_asha": "TIMEOUT"}
        self.desk.cancel([booking])
        self.rounds(20)
        self.catalex.refuse = {}
        self.rounds(3)
        self.assertEqual((len(self.told()), self.catalex.direct), (1, {}))

    def test_someone_who_never_wrote_is_shown_as_unreachable(self):
        self.desk.create("Ben", "2027-01-05T10:00", phone="+15550100002")
        self.rounds(4)
        self.assertEqual(self.catalex.delegations, {})
        self.assertIn("never written", notify.recent()[0]["result"])
        self.assertEqual(len(notify.recent()), 1)

    def test_told_in_chat_first_means_no_second_message(self):
        asha = self.customer()
        booking = self.book(asha, "2027-01-05T10:00")
        self.desk.cancel([booking])
        self.notifier.step()
        self.assertEqual(len(self.desk.tell_first(asha)), 1)
        self.rounds()
        self.assertEqual(self.catalex.delegations, {})

    def test_a_message_without_an_outcome_is_reported_and_stays_news(self):
        booking = self.book(self.customer(), "2027-01-08T10:00")
        for refuse, outcome in (({}, "delivered_to_agent"), ({"ct_asha": "DELEGATE_NOT_ALLOWED"}, "held")):
            self.catalex.refuse, self.catalex.outcome, self.catalex.direct_outcome = refuse, {"status": outcome}, {"status": outcome}
            self.desk.move([{"booking_id": booking, "start": f"2027-01-0{5 if refuse else 6}T10:00"}])
            self.rounds(5)
            self.assertEqual(notify.recent()[0]["result"], "being told now")
            self.clock += timedelta(minutes=31)
            self.rounds(3)
            self.assertEqual(notify.unreported_failures(), ["Asha"])
        self.assertEqual(len(self.desk.tell_first(self.customer())), 1)

    def test_the_website_leaves_failures_for_the_chat(self):
        from appointments.tools import Session
        files.write(self.home / "data/outbox.json", [{"id": "1", "state": "failed", "name": "Asha", "sentences": [], "customer": "c", "states": {}}])
        self.assertNotIn("could_not_tell", Session("owner", desk=self.desk, chat=False).call("show_bookings", {}))
        self.assertEqual(Session("owner", desk=self.desk).call("show_bookings", {})["could_not_tell"], ["Asha"])

    def test_a_held_message_is_not_called_told_or_sent_twice(self):
        self.book(self.customer(), "2027-01-08T10:00")
        self.catalex.outcome = {"status": "turn_done", "messages_sent": 0, "messages_held": 1}
        self.desk.move_day("2027-01-08", "2027-01-11")
        self.rounds(8)
        self.assertEqual((self.catalex.direct, notify.unreported_failures()), ({}, ["Asha"]))

    def test_it_waits_while_catalex_is_stopped(self):
        self.book(self.customer(), "2027-01-08T10:00")
        self.desk.move_day("2027-01-08", "2027-01-11")
        self.catalex.refuse = {"ct_asha": "RELAY_STOPPED"}
        self.rounds(20)
        self.assertEqual(notify.recent()[0]["result"], "being told now")
        self.catalex.refuse = {}
        self.rounds(5)
        self.assertEqual((self.told(), notify.recent()[0]["result"]), (["ct_asha"], "told"))
