import importlib.util
import tempfile
import unittest
from pathlib import Path

spec = importlib.util.spec_from_file_location("money", Path(__file__).parents[1] / "agent/money.py")
money = importlib.util.module_from_spec(spec)
spec.loader.exec_module(money)


class MoneyTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        money.PEOPLE = Path(folder.name)
        self.diary = money.Diary("ct_a-1")

    def test_totals_are_exact_and_compared_with_budgets(self):
        for _ in range(3):
            self.diary.add("spent", "0.10", "Coffee", "x", "2026-01-05")
        self.diary.add("spent", "1,250.55", "bills", "rent", "2026-01-31")
        self.diary.add("spent", "99", "bills", "next month", "2026-02-01")
        self.diary.add("income", "2000", "income", "pay", "2026-01-01")
        self.diary.budget("bills", "1200")
        self.assertEqual(self.diary.month("2026-01"),
                         "2026-01: spent 1250.85, received 2000.00, left 749.15\n"
                         "- bills: 1250.55 of 1200.00 (50.55 over)\n- coffee: 0.30")

    def test_remove_keeps_other_numbers(self):
        self.diary.add("spent", "1", "a", "one", "2026-01-01")
        self.diary.add("spent", "2", "a", "two", "2026-01-01")
        self.diary.remove("#1")
        self.assertIn("#3", self.diary.add("spent", "3", "a", "three", "2026-01-01"))
        self.assertEqual([r["id"] for r in self.diary.rows()], ["2", "3"])

    def test_people_are_separate_and_bad_input_is_refused(self):
        self.diary.add("spent", "1", "a", 'quote " and, comma', "2026-01-01")
        self.assertEqual(self.diary.rows()[0]["note"], 'quote " and, comma')
        self.assertEqual(money.Diary("ct_b").rows(), [])
        for bad in (lambda: money.Diary("../ct_a"), lambda: money.money("NaN"), lambda: money.money("-5"),
                    lambda: money.day("2026-02-30"), lambda: money.month("2026-13")):
            with self.assertRaises(SystemExit):
                bad()


if __name__ == "__main__":
    unittest.main()
