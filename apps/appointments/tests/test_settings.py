import unittest
from datetime import date

from appointments import settings
from appointments.settings import Invalid, parse
from tests.base import Case


class ParseTests(unittest.TestCase):
    def test_good_values(self):
        for key, text, value in [
            ("days", "mon-fri", [0, 1, 2, 3, 4]), ("days", "Saturday to Monday", [0, 5, 6]), ("days", "tue, thu and sat", [1, 3, 5]),
            ("days", "daily", list(range(7))), ("hours", "9am - 5:30 pm", ["09:00", "17:30"]), ("hours", "10:00-18:00", ["10:00", "18:00"]),
            ("hours", "12am to 12pm", ["00:00", "12:00"]), ("breaks", "1pm-2pm, 11:00-11:15", [["11:00", "11:15"], ["13:00", "14:00"]]),
            ("breaks", "none", []), ("duration", "45 minutes", 45), ("mode", "per day", "per-day"), ("timezone", "Europe/London", "Europe/London"),
            ("phone", "+1 (555) 010-0200", "+15550100200"), ("phone", "", ""), ("phone", "0044 20 7946 0000", "+442079460000"),
            ("services", "Haircut | $20 | 30 min\nColour", [{"name": "Haircut", "price": "$20", "note": "30 min"}, {"name": "Colour"}]),
            ("faq", "Parking? | Behind the shop", [{"question": "Parking?", "answer": "Behind the shop"}]),
        ]:
            with self.subTest(key=key, text=text):
                self.assertEqual(parse(key, text), value)

    def test_bad_values_say_how_to_fix(self):
        for key, text in [("days", "funday"), ("days", ""), ("hours", "5pm-9am"), ("hours", "25:00-26:00"), ("hours", "9"), ("hours", "13pm-14pm"),
                          ("breaks", "13:00-14:00, 13:30-15:00"), ("duration", "4"), ("duration", "-30"), ("timezone", "Mars/Base"), ("timezone", "../etc"),
                          ("phone", "98765 43210"), ("name", " "), ("name", "x" * 81), ("mode", "sometimes"), ("faq", "Only a question"), ("nonsense", "1")]:
            with self.subTest(key=key, text=text), self.assertRaises(Invalid) as caught:
                parse(key, text)
            self.assertGreater(len(str(caught.exception)), 10)

    def test_shown_values_read_back(self):
        values = settings.merge(settings.defaults(), {"name": "A", "days": "mon-wed,sat", "breaks": "13:00-14:00", "services": "Cut | $20\nWash | | quick", "faq": "Q | A"})
        for key in settings.SPEC:
            with self.subTest(key=key):
                self.assertEqual(parse(key, settings.show(key, values[key])), values[key])

    def test_settings_are_checked_together(self):
        with self.assertRaises(Invalid):
            settings.merge(settings.defaults(), {"breaks": "18:00-19:00"})
        with self.assertRaises(Invalid):
            settings.merge(settings.defaults(), {"hours": "9:00-9:20"})


class PublicTests(Case):
    def test_customers_learn_only_public_facts(self):
        shown = settings.public(settings.load(), date(2027, 1, 4))
        self.assertEqual(shown["name"], "Sunrise Studio")
        self.assertEqual(shown["today"], "Monday 2027-01-04")
        self.assertEqual(shown["assistant_name"], "Sunrise Studio assistant")
        self.assertNotIn("max-upcoming", shown)
        self.assertNotIn("per-day", shown)

    def test_units_mean_what_they_say(self):
        for key, text, value in [("gap", "1 hour", 60), ("gap", "15 min", 15), ("cancel-hours", "2 days", 48), ("days-ahead", "3 weeks", 21), ("days-ahead", "2 months", 60), ("ask-reason", "Yes", "yes")]:
            self.assertEqual(settings.parse(key, text), value)
        for key, text in [("gap", "2 days"), ("max-upcoming", "3 cats")]:
            with self.assertRaises(settings.Invalid):
                settings.parse(key, text)
