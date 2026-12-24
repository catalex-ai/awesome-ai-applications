import shutil
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path

SCRIPT = Path(__file__).parents[1] / "agent/repo.py"


class EngineerRepoTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.source, self.agent = Path(folder.name) / "source", Path(folder.name) / "agent"
        self.source.mkdir()
        self.agent.mkdir()
        shutil.copy(SCRIPT, self.agent)
        self.git("init", "-q", "-b", "main")
        (self.source / "a.txt").write_text("one\n")
        self.git("add", ".")
        self.git("commit", "-qm", "first")
        self.run_it("setup", self.source, "grep -q two a.txt")

    def git(self, *args):
        return subprocess.run(["git", "-c", "user.name=t", "-c", "user.email=t@example.com", *args],
                              cwd=self.source, check=True, capture_output=True, text=True).stdout

    def run_it(self, *args):
        done = subprocess.run([sys.executable, self.agent / "repo.py", *map(str, args)], capture_output=True, text=True)
        self.assertEqual(done.stderr, "")
        return done.returncode, done.stdout

    def test_a_job_hands_over_a_branch_and_leaves_the_rest_alone(self):
        (self.source / "a.txt").write_text("the owner's unsaved work\n")
        main = self.git("rev-parse", "main")
        self.assertIn("agent/fix-it", self.run_it("start", "Fix it!")[1])
        self.assertIn("FAILED", self.run_it("test")[1])
        (self.agent / "repo/a.txt").write_text("two\n")
        (self.agent / "repo/new.txt").write_text("new\n")
        self.assertIn("+new", self.run_it("diff")[1])
        self.assertIn("PASSED", self.run_it("test")[1])
        self.assertIn("Handed over as agent/fix-it", self.run_it("save", "Fix it")[1])
        self.assertEqual(self.git("show", "agent/fix-it:a.txt"), "two\n")
        self.assertEqual((self.source / "a.txt").read_text(), "the owner's unsaved work\n")
        self.assertEqual(self.git("rev-parse", "main"), main)
        self.assertEqual(self.git("branch", "--show-current"), "main\n")

    def test_unsaved_work_is_not_thrown_away(self):
        self.run_it("start", "one")
        (self.agent / "repo/a.txt").write_text("half done\n")
        code, text = self.run_it("start", "two")
        self.assertEqual(code, 1)
        self.assertIn("unsaved changes", text)
        self.assertIn("Dropped", self.run_it("drop")[1])
        self.assertEqual(self.run_it("start", "two")[0], 0)

    def test_new_work_starts_from_the_latest_and_keeps_installed_packages(self):
        (self.agent / "repo/.git/info/exclude").write_text("node_modules\n")
        (self.agent / "repo/node_modules").mkdir()
        (self.source / "b.txt").write_text("newer\n")
        self.git("add", ".")
        self.git("commit", "-qm", "second")
        self.assertEqual(self.run_it("start", "one")[0], 0)
        self.assertTrue((self.agent / "repo/b.txt").exists())
        self.assertTrue((self.agent / "repo/node_modules").exists())
        self.assertIn("no branch called nope", self.run_it("start", "two", "nope")[1])

    def test_a_job_can_be_saved_twice(self):
        self.run_it("start", "one")
        for text in ("two\n", "three\n"):
            (self.agent / "repo/a.txt").write_text(text)
            self.assertEqual(self.run_it("save", "step")[0], 0)
        self.assertEqual(self.git("show", "agent/one:a.txt"), "three\n")
        self.assertIn("Nothing changed", self.run_it("save", "again")[1])

    def test_files_made_by_the_test_run_stay_out_of_the_branch(self):
        self.run_it("setup", self.source, "mkdir -p cache && echo x > cache/x && echo ok")
        self.run_it("start", "one")
        (self.agent / "repo/mine.txt").write_text("mine\n")
        self.assertIn("PASSED", self.run_it("test")[1])
        self.run_it("save", "Mine")
        self.assertEqual(self.git("ls-tree", "-r", "--name-only", "agent/one"), "a.txt\nmine.txt\n")

    def test_refusals(self):
        self.assertEqual(self.run_it("save", "x")[0], 1)
        self.run_it("start", "one")
        self.assertIn("Nothing changed", self.run_it("save", "x")[1])
        subprocess.run(["git", "switch", "-qC", "main"], cwd=self.agent / "repo", check=True)
        self.assertIn("Not on an agent/ branch", self.run_it("save", "x")[1])
        self.assertEqual(self.run_it("push", "origin", "main")[0], 1)


if __name__ == "__main__":
    unittest.main()
