import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "agent/repo.py"


class ReviewerRepoTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source, self.agent = Path(folder.name) / "source", Path(folder.name) / "agent"
        self.source.mkdir()
        self.agent.mkdir()
        shutil.copy(SCRIPT, self.agent)
        self.git("init", "-q", "-b", "main")
        self.commit("a.py", "one\n")
        self.git("switch", "-qc", "feature/x")
        self.commit("a.py", "two\n")
        self.git("switch", "-q", "main")
        self.run_it("setup", self.source)

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                              cwd=self.source, check=True, capture_output=True, text=True).stdout

    def commit(self, name, text):
        (self.source / name).write_text(text)
        self.git("add", ".")
        self.git("commit", "-qm", "change " + name)

    def run_it(self, *args):
        done = subprocess.run([sys.executable, self.agent / "repo.py", *map(str, args)], capture_output=True, text=True)
        self.assertEqual(done.stderr, "")
        return done.returncode, done.stdout

    def test_reading(self):
        self.assertIn("feature/x", self.run_it("branches")[1])
        self.assertIn("a.py", self.run_it("files", "main", "feature/x")[1])
        self.assertIn("+two", self.run_it("diff", "main", "feature/x", "a.py")[1])
        self.assertEqual(self.run_it("file", "feature/x", "a.py")[1], "two\n\n")
        self.assertIn("a.py:1:two", self.run_it("find", "feature/x", "tw")[1])
        self.assertIn("Nothing found", self.run_it("find", "main", "absent")[1])

    def test_options_cannot_be_smuggled_in(self):
        target = self.agent / "stolen"
        for args in (("diff", f"--output={target}", "main"), ("show", f"--output={target}"), ("log", "--all"),
                     ("push", "origin"), ("diff", "main", "nope")):
            self.assertEqual(self.run_it(*args)[0], 1, args)
        self.run_it("diff", "main", "feature/x", f"--output={target}")
        self.assertFalse(target.exists())


if __name__ == "__main__":
    unittest.main()
