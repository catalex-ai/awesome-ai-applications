"""Release Writer on a small repository made for the test."""
import os
import subprocess
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1] / "agent"), str(HERE.parents[3])]
import repo  # noqa: E402
import server  # noqa: E402
from kit import mcp, people, store  # noqa: E402


class ReleaseTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        top = Path(folder.name).resolve()
        self.source, home, self.clock = top / "shop", top / "agent", 0
        home.mkdir()
        for patch in (mock.patch.object(store, "HOME", home), mock.patch.object(people, "_acting", None), mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": "ct_owner"})):
            patch.start()
            self.addCleanup(patch.stop)
        store.setting("timezone", "UTC")
        subprocess.run(["git", "init", "-q", "-b", "main", self.source], check=True)
        self.commit("Start", "app.py")
        self.git("tag", "v1.0")
        with store.change() as db:
            db.execute("INSERT INTO kit_owner VALUES('ct_owner')")

    def git(self, *args):
        self.clock += 60
        stamp = f"{1790000000 + self.clock} +0000"
        env = os.environ | {"GIT_AUTHOR_DATE": stamp, "GIT_COMMITTER_DATE": stamp}
        return subprocess.run(["git", "-c", "user.name=Tester", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *args], cwd=self.source, check=True, capture_output=True, text=True, env=env).stdout.strip()

    def commit(self, message, file):
        path = self.source / file
        path.parent.mkdir(parents=True, exist_ok=True)
        path.write_text(f"{message}\npassword = 'hunter22x'\n")
        self.git("add", "-A")
        self.git("commit", "-qm", message)
        return self.git("rev-parse", "HEAD")

    def merge(self, branch, message, *files):
        self.git("switch", "-qc", branch)
        for file in files:
            self.commit(f"work on {file}", file)
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", message, branch)
        return self.git("rev-parse", "HEAD")

    def prepare(self):
        with mock.patch("builtins.print"):
            repo.setup(self.source)

    def ok(self, name, /, **arguments):
        text, failed = mcp.call(name, arguments)
        self.assertFalse(failed, text)
        return text

    def refused(self, name, /, **arguments):
        text, failed = mcp.call(name, arguments)
        self.assertTrue(failed, text)
        return text

    def items(self):
        return {r["item"]: r for r in store.rows("SELECT * FROM items")}

    def test_work_is_grouped_by_pull_request(self):
        self.merge("gift", "Merge pull request #12 from acme/gift\n\nAdd gift cards", "gift.py", "card.py")
        self.commit("Faster search (#13)", "search.py")
        plain = self.commit("Tidy tests", "tests/test_app.py")
        self.git("switch", "-qc", "develop")
        self.commit("Fix totals (#14)", "total.py")
        self.git("switch", "-q", "main")
        self.git("merge", "-q", "--no-ff", "-m", "Merge branch 'develop'", "develop")
        self.prepare()
        text = self.ok("start_release", name="v1.1")
        self.assertIn("4 pieces of work from v1.0", text)
        self.assertEqual(set(self.items()), {"#12", "#13", "#14", plain[:9]})
        self.assertEqual(self.items()["#12"]["title"], "Add gift cards")
        self.assertIn("probably internal", self.items()[plain[:9]]["hint"])
        shown = self.ok("read_item", release="v1.1", item="#12")
        self.assertIn("+++ b/gift.py", shown)
        self.assertIn("+++ b/card.py", shown)
        self.assertNotIn("hunter22x", shown)

    def test_every_piece_needs_a_decision_and_every_line_a_source(self):
        one, two, three = self.commit("Add mugs (#2)", "mug.py"), self.commit("Change rounding", "round.py"), self.commit("chore: bump", "x.py")
        self.git("remote", "add", "origin", "git@github.com:acme/shop.git")
        with mock.patch.dict(os.environ, {"GIT_SSH_COMMAND": "/usr/bin/false"}):
            self.prepare()
            self.assertIn("couldn't reach", self.ok("start_release", name="v1.1"))
        self.assertIn("maybe internal", self.items()[three[:9]]["hint"])
        lines = [{"items": ["#2"], "kind": "new", "note": "Mugs in the catalogue", "customer": "You can buy mugs."}, {"items": [three[:9]], "kind": "internal", "note": "version bump"}]
        self.assertIn("2 of 3", self.ok("write_lines", release="v1.1", lines=lines))
        self.assertIn(two[:9], self.refused("save_draft", release="v1.1"))
        self.assertIn("Do totals change?", self.ok("write_lines", release="v1.1", lines=[{"items": [two[:9]], "kind": "unclear", "note": "Do totals change?"}]))
        self.assertIn("Do totals change?", self.refused("save_draft", release="v1.1"))
        self.ok("write_lines", release="v1.1", lines=[{"items": [two[:9]], "kind": "fixed", "note": "Totals round to the cent"}])
        text = self.ok("save_draft", release="v1.1")
        self.assertIn("- Mugs in the catalogue ([#2](https://github.com/acme/shop/pull/2))", text)
        self.assertIn(f"commit/{two})", text)
        self.assertNotIn("version bump", text)
        self.assertNotIn("round", text.split("CUSTOMER UPDATE")[1])
        self.ok("save_draft", release="v1.1")
        self.assertEqual(sorted(p.name for p in (store.HOME / "data/drafts").iterdir()), ["v1.1-draft-1", "v1.1-draft-2"])
        self.assertIn(one[:9], (store.HOME / "data/drafts/v1.1-draft-1/sources.md").read_text())

    def test_bad_lines_change_nothing(self):
        self.commit("Add mugs (#2)", "mug.py")
        self.prepare()
        self.ok("start_release", name="v1.1")
        good = {"items": ["#2"], "kind": "new", "note": "Mugs"}
        for bad in ({"items": ["#99"]}, {"items": []}, {"items": "#2"}, {"items": [2]}, {"kind": "great"}, {"note": ""}, {"note": "a\nb"}, {"extra": 1}, {"items": ["#2", "#2"]}):
            self.refused("write_lines", release="v1.1", lines=[good | bad])
        self.refused("write_lines", release="v1.1", lines=[good, good])
        self.refused("write_lines", release="v9", lines=[good])
        self.assertEqual(store.rows("SELECT * FROM lines"), [])

    def test_undone_work_stays_out(self):
        a = self.commit("Add mugs (#2)", "mug.py")
        self.git("revert", "--no-edit", a)
        b = self.merge("cups", "Merge pull request #3 from acme/cups\n\nAdd cups", "cup.py", "saucer.py")
        self.git("revert", "-m", "1", "--no-edit", b)
        c = self.commit("Add plates (#4)", "plate.py")
        self.git("revert", "--no-edit", c)
        self.git("revert", "--no-edit", "HEAD")
        self.prepare()
        self.ok("start_release", name="v1.1")
        rows = self.items()
        self.assertIn("isn't in this release", rows["#2"]["hint"])
        self.assertIn("isn't in this release", rows["#3"]["hint"])
        self.assertEqual(rows["#4"]["hint"], "")
        self.assertIn("undone", self.refused("write_lines", release="v1.1", lines=[{"items": ["#2"], "kind": "new", "note": "Mugs"}]))

    def test_the_next_release_starts_where_the_last_ended(self):
        self.commit("Add mugs (#2)", "mug.py")
        self.prepare()
        self.ok("start_release", name="v1.1")
        self.refused("mark_released", release="v1.1")
        self.ok("write_lines", release="v1.1", lines=[{"items": ["#2"], "kind": "new", "note": "Mugs", "customer": "Mugs are here."}])
        self.commit("Add cups (#3)", "cup.py")
        self.assertIn("1 of 2", self.ok("start_release", name="v1.1"))  # later work joins, the decision stays
        self.ok("write_lines", release="v1.1", lines=[{"items": ["#3"], "kind": "internal", "note": "not on sale yet"}])
        self.ok("save_draft", release="v1.1")
        self.ok("remember_style", rule="No exclamation marks")
        self.ok("mark_released", release="v1.1")
        self.refused("start_release", name="v1.1")
        self.assertIn("Nothing was merged", self.refused("start_release", name="v1.2"))
        self.commit("Add bowls (#4)", "bowl.py")
        text = self.ok("start_release", name="v1.2")
        self.assertIn("1 pieces of work from the last release, v1.1", text)
        self.assertIn("No exclamation marks", text)
        self.assertIn("Mugs are here.", text)
        self.ok("forget_style", number=1)
        self.refused("forget_style", number=1)

    def test_points_that_make_no_sense(self):
        self.commit("Add mugs (#2)", "mug.py")
        self.prepare()
        for bad in ({"start": "nope"}, {"start": "--all"}, {"end": "v1.0", "start": "main"}, {"name": "../x"}):
            self.refused("start_release", **({"name": "v1.1"} | bad))
        self.assertEqual(store.rows("SELECT * FROM releases"), [])
        self.assertIn("from v1.0", self.ok("start_release", name="v1.1", start="v1.0", end="main"))

    def test_general_scheduling_is_not_offered(self):
        self.assertFalse({"remind", "schedule_work", "scheduled", "unschedule"} & set(mcp.TOOLS))

    def test_other_people_get_nothing(self):
        r = {"release": "v1"}
        calls = {"start_release": {"name": "v1"}, "read_item": r | {"item": "#1"}, "write_lines": r | {"lines": []}, "show_release": {}, "save_draft": r, "mark_released": r,
                 "remember_style": {"rule": "x"}, "forget_style": {"number": 1}}
        self.assertEqual(set(calls), {n for n in mcp.TOOLS if getattr(server, n, None) is mcp.TOOLS[n][0]})
        with mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": "ct_other"}):
            for name, arguments in calls.items():
                self.assertIn("Only the owner", self.refused(name, **arguments), name)


if __name__ == "__main__":
    unittest.main()
