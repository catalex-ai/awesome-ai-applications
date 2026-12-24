import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "agent/table.py"


class TableTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.file = Path(folder.name) / "sales.csv"
        self.file.write_text('Region,Net Sales,ID\nNorth,"$1,200.50",007\nSouth,300,008\nNorth,,009\n')

    def run_it(self, *args):
        done = subprocess.run([sys.executable, SCRIPT, *map(str, args)], capture_output=True, text=True)
        self.assertEqual(done.stderr, "")
        return done.returncode, done.stdout

    def test_describe_and_query(self):
        code, text = self.run_it(self.file)
        self.assertEqual(code, 0)
        self.assertIn("data: 3 rows", text)
        self.assertIn("- net_sales (number): 1 blank", text)
        self.assertIn("007", text)
        self.assertEqual(self.run_it(self.file, "SELECT region, sum(net_sales) FROM data GROUP BY 1")[1],
                         "region | sum(net_sales)\nNorth | 1200.5\nSouth | 300\n")

    def test_two_files_join(self):
        other = self.file.with_name("b.tsv")
        other.write_text("region\tboss\nNorth\tAsha\nSouth\tTom\n")
        self.assertIn("Tom", self.run_it(self.file, other, "SELECT boss FROM data JOIN data2 USING (region) WHERE id='008'")[1])

    def test_only_reading_is_possible(self):
        before = self.file.read_text()
        for query in ("WITH x AS (SELECT 1) DELETE FROM data", "SELECT load_extension('x')", "SELECT 1; DROP TABLE data"):
            code, text = self.run_it(self.file, query)
            self.assertEqual(code, 1, query)
            self.assertIn("didn't work", text)
        self.assertEqual(self.file.read_text(), before)

    def test_excel_is_explained(self):
        self.file.write_bytes(b"PK\x03\x04\0\0")
        self.assertIn("export the sheet as CSV", self.run_it(self.file)[1])


if __name__ == "__main__":
    unittest.main()
