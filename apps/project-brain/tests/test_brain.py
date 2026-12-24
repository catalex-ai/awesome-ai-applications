"""Project Brain on small repositories made for the test."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

HERE = Path(__file__).resolve()
sys.path[:0] = [str(HERE.parents[1] / "agent"), str(HERE.parents[3])]
import clean  # noqa: E402
import index  # noqa: E402
import repo  # noqa: E402
import server  # noqa: E402
from kit import clock, mcp, people, store  # noqa: E402

FAKE_KEY = "ghp_" + "a1B2" * 9


class BrainTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.top = Path(folder.name).resolve()
        self.source, home = self.top / "shop", self.top / "agent"
        home.mkdir()
        for patch in (mock.patch.object(store, "HOME", home), mock.patch.object(people, "_acting", None), mock.patch.object(repo, "FRESH", 0),
                      mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": "ct_owner"})):
            patch.start()
            self.addCleanup(patch.stop)
        store.setting("timezone", "UTC")
        subprocess.run(["git", "init", "-q", "-b", "main", self.source], check=True)
        self.commit("Start the shop", "2026-11-01T10:00:00+00:00", **{
            "README.md": "# Shop\n\nSells tea.\n", "pay/charge.py": "RETRIES = 1\n\n\ndef charge_card(order):\n    return send(order)\n",
            "pay/send.py": "def send(order):\n    return order\n", ".env": "KEY=hidden-value\n", "node_modules/x/i.js": "charge_card()\n",
            "logo.png": "x", "blob.dat": "a\0b", "config.yaml": f"password: hunter22\ntoken: {FAKE_KEY}\nport: 80\n"})
        with mock.patch("builtins.print"):
            repo.setup(self.source)
        with store.change() as db:
            db.execute("INSERT INTO kit_owner VALUES('ct_owner')")

    def git(self, *args, at=None, date="2026-11-01T10:00:00+00:00"):
        env = os.environ | {"GIT_AUTHOR_DATE": date, "GIT_COMMITTER_DATE": date}
        return subprocess.run(["git", "-c", "user.name=Tester", "-c", "user.email=t@example.com", "-c", "commit.gpgsign=false", *args],
                              cwd=at or self.source, check=True, capture_output=True, text=True, env=env).stdout.strip()

    def commit(self, message, date, at=None, **files):
        for name, text in files.items():
            file = (at or self.source) / name
            file.parent.mkdir(parents=True, exist_ok=True)
            file.write_text(text)
        self.git("add", "-A", "-f", at=at)
        self.git("commit", "-qm", message, at=at, date=date)
        return self.git("rev-parse", "HEAD", at=at)

    def ok(self, name, /, **arguments):
        text, failed = mcp.call(name, arguments)
        self.assertFalse(failed, text)
        return text

    def refused(self, name, /, **arguments):
        text, failed = mcp.call(name, arguments)
        self.assertTrue(failed, text)
        return text

    def test_answers_carry_file_line_and_commit(self):
        sha = self.git("rev-parse", "HEAD")
        found = self.ok("search", question="how do we charge a card?")
        self.assertIn(f"main at {sha[:9]}", found)
        self.assertIn("--- pay/charge.py", found)
        self.assertIn("4: def charge_card(order):", found)
        self.assertEqual(self.ok("find_text", text="charge_card").count("charge_card"), 1)  # not from node_modules
        self.assertIn("4: def charge_card", self.ok("read_code", path="pay/charge.py", first=4))
        self.refused("read_code", path="pay/charge.py", first=99)

    def test_secrets_binaries_and_vendored_files_stay_out(self):
        for path in (".env", "node_modules/x/i.js", "logo.png", "blob.dat", "../agent/data/agent.db", "nope", ""):
            self.refused("read_code", path=path)
            self.refused("why", path=path, first=1, last=1)
        for shown in (self.ok("read_code", path="config.yaml"), self.ok("search", question="password token port"), self.ok("show_commit", commit="main")):
            self.assertNotIn("hunter22", shown)
            self.assertNotIn(FAKE_KEY, shown)
            self.assertNotIn("hidden-value", shown)
        self.assertIn("3: port: 80", self.ok("read_code", path="config.yaml"))
        self.assertIn("Nothing found", self.ok("find_text", text="hunter22"))
        self.assertNotIn(b"hidden-value", (store.HOME / "data/agent.db").read_bytes())
        self.assertIn("1 may hold secrets", self.ok("overview"))

    def test_only_changed_files_are_read_again(self):
        self.ok("overview")
        self.git("rm", "-q", "pay/send.py")
        sha = self.commit("Retry twice", "2026-11-02T10:00:00+00:00", **{"pay/charge.py": "RETRIES = 2\n"})
        with mock.patch.object(repo, "contents", side_effect=repo.contents) as read:
            self.assertIn("RETRIES = 2", self.ok("search", question="retries"))
        self.assertEqual(list(read.call_args[0][0]), ["pay/charge.py"])
        self.assertIn("Nothing found", self.ok("search", question="def send"))
        self.assertEqual(store.setting("indexed"), sha)

    def test_a_stopped_update_finishes_next_time(self):
        self.commit("Two", "2026-11-02T10:00:00+00:00", **{"a.py": "apple = 1\n", "b.py": "banana = 1\n"})
        real, calls = index.library.put, []

        def stops(*args, **more):
            calls.append(args)
            if len(calls) == 2:
                raise OSError("power cut")
            return real(*args, **more)
        with mock.patch.object(index.library, "put", stops), mock.patch.object(sys, "stderr"):
            self.refused("search", question="apple")
        self.assertIn("a.py", self.ok("search", question="apple"))
        self.assertIn("b.py", self.ok("search", question="banana"))

    def test_new_work_on_the_remote_arrives_without_touching_the_folder(self):
        self.git("clone", "-q", "--bare", str(self.source), str(self.top / "hub.git"), at=self.top)
        self.git("remote", "add", "origin", str(self.top / "hub.git"))
        self.git("clone", "-q", str(self.top / "hub.git"), str(self.top / "mate"), at=self.top)
        sha = self.commit("Add gift cards", "2026-11-03T10:00:00+00:00", at=self.top / "mate", **{"gift.py": "gift = 1\n"})
        self.git("push", "-q", "origin", "main", at=self.top / "mate")
        before = self.git("for-each-ref")
        self.assertIn(sha[:9], self.ok("search", question="gift"))
        self.assertEqual(self.git("for-each-ref"), before)
        local = self.commit("Local, not pushed", "2026-11-04T10:00:00+00:00", **{"x.py": "x = 1\n"})
        self.assertIn(sha[:9], self.ok("overview"))  # the two went separate ways, so the remote counts
        self.git("remote", "set-url", "origin", str(self.top / "moved.git"))
        self.assertIn("couldn't reach", self.ok("overview"))
        self.assertNotIn(local[:9], self.ok("overview"))

    def test_nothing_in_the_repository_runs(self):
        trap = self.top / "ran"
        hook = self.source / ".git/hooks/post-checkout"
        hook.parent.mkdir(exist_ok=True)
        hook.write_text(f"#!/bin/sh\ntouch {trap}\n")
        hook.chmod(0o755)
        self.git("config", "core.fsmonitor", f"touch {trap}")
        self.git("config", "diff.x.textconv", f"touch {trap}")
        self.git("remote", "add", "origin", f"ext::sh -c 'touch {trap}'")
        self.commit("Trap", "2026-11-05T10:00:00+00:00", **{".gitattributes": "*.py diff=x\n", "t.py": "t = 1\n"})
        trap.unlink(missing_ok=True)
        self.ok("overview")
        self.ok("show_commit", commit="main")
        self.ok("why", path="t.py", first=1, last=1)
        self.assertFalse(trap.exists())

    def test_notes_go_out_of_date_with_their_files(self):
        self.refused("save_note", kind="gotcha", text="x", files=[])
        self.assertIn("nope.py", self.refused("save_note", kind="gotcha", text="x", files=["nope.py"]))
        self.assertEqual(self.ok("notes"), "None.")  # a refused note leaves nothing behind
        self.assertIn("still matches", self.ok("save_note", kind="gotcha", text="A slow bank bills twice when charges retry.", files=["pay/charge.py"]))
        self.commit("Other", "2026-11-02T10:00:00+00:00", **{"README.md": "# Tea shop\n"})
        self.assertEqual(self.ok("notes", only_out_of_date=True), "None.")
        sha = self.commit("Send a key with each charge", "2026-11-03T10:00:00+00:00", **{"pay/charge.py": "RETRIES = 3\n"})
        stale = self.ok("search", question="bank bills twice")
        self.assertIn("OUT OF DATE", stale)
        self.assertIn(f"pay/charge.py changed in {sha[:9]} (Send a key", stale)
        self.assertIn("still matches", self.ok("check_note", number=1, text="Charges are safe to retry."))
        self.git("rm", "-q", "pay/charge.py")
        self.commit("Remove charging", "2026-11-04T10:00:00+00:00")
        self.assertIn("is gone", self.ok("notes"))
        self.ok("forget_note", number=1)
        self.assertEqual(self.ok("notes"), "None.")

    def test_changes_since_a_date_include_work_merged_later(self):
        self.git("switch", "-qc", "feature")
        self.commit("Add refunds\n\nCustomers asked for them.", "2026-11-05T10:00:00+00:00", **{"refund.py": "r = 1\n"})
        self.git("switch", "-q", "main")
        self.commit("Fix a typo", "2026-11-10T10:00:00+00:00", **{"README.md": "# The shop\n"})
        self.git("merge", "-q", "--no-ff", "-m", "Merge refunds", "feature", date="2026-11-20T10:00:00+00:00")
        found = self.ok("changes", since="2026-11-15")
        self.assertIn("why: Customers asked for them.", found)
        self.assertIn("refund.py", found)
        self.assertNotIn("Fix a typo", found)
        self.assertNotIn("Add refunds", self.ok("changes", since="2026-11-02", until="2026-11-15"))
        self.assertIn("Nothing changed there", self.ok("changes", since="2026-11-15", path="pay"))
        self.assertIn("Customers asked", self.ok("why", path="refund.py", first=1, last=1))
        for bad in ("2026-99-01", "--output=x", "nope"):
            self.refused("changes", since=bad)

    def test_general_scheduling_is_not_offered(self):
        self.assertFalse({"remind", "schedule_work"} & set(mcp.TOOLS))

    def test_other_people_get_nothing(self):
        self.ok("save_note", kind="decision", text="We only sell tea.", files=["README.md"])
        calls = {"overview": {}, "search": {"question": "tea"}, "find_text": {"text": "tea"}, "read_code": {"path": "README.md"}, "why": {"path": "README.md", "first": 1, "last": 1},
                 "changes": {"since": "2026-01-01"}, "show_commit": {"commit": "main"}, "save_note": {"kind": "gotcha", "text": "x", "files": ["README.md"]}, "notes": {},
                 "check_note": {"number": 1}, "forget_note": {"number": 1}, "update_now": {}, "daily_update": {"at": "09:00"}, "digest": {}}
        self.assertEqual(set(calls), {n for n in mcp.TOOLS if getattr(server, n, None) is mcp.TOOLS[n][0]})
        with mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": "ct_other"}):
            for name, arguments in calls.items():
                self.assertIn("Only the owner", self.refused(name, **arguments), name)

    def test_daily_update_tells_each_change_once(self):
        self.ok("daily_update", at="09:00")
        self.ok("daily_update", at="08:00")
        self.assertEqual([r["at"] for r in store.rows("SELECT at FROM kit_jobs")], ["08:00"])
        self.assertEqual(self.ok("digest"), clock.QUIET)
        store.setting("digest ct_owner", store.setting("digest ct_owner").rsplit(" ", 1)[0] + " 0")
        self.commit("Add mugs", "2026-11-06T10:00:00+00:00", **{"mug.py": "m = 1\n"})
        self.assertIn("Add mugs", self.ok("digest"))
        self.assertIn("Add mugs", self.ok("digest"))  # a retry moments later
        store.setting("digest ct_owner", store.setting("digest ct_owner").rsplit(" ", 1)[0] + f" {time.time() - 3600}")
        self.assertEqual(self.ok("digest"), clock.QUIET)
        self.ok("daily_update", at="")
        self.assertEqual(store.rows("SELECT * FROM kit_jobs"), [])

    def test_following_another_branch(self):
        self.git("switch", "-qc", "next")
        sha = self.commit("Next", "2026-11-06T10:00:00+00:00", **{"next.py": "n = 1\n"})
        self.git("switch", "-q", "main")
        self.assertIn("no branch", self.refused("update_now", branch="nope"))
        self.assertIn(f"next at {sha[:9]}", self.ok("update_now", branch="next"))
        with self.assertRaises(SystemExit):
            repo.setup(self.top)
        self.assertEqual(json.loads((store.HOME / "repo.json").read_text())["source"], str(self.source))


class CleanTest(unittest.TestCase):
    def test_logs_lose_secrets_and_keep_the_rest(self):
        key = "-----BEGIN RSA PRIVATE KEY-----\nabc\ndef\n-----END RSA PRIVATE KEY-----\nnext"
        self.assertEqual(clean.text(key), f"{clean.GONE}\n{clean.GONE}\n{clean.GONE}\n{clean.GONE}\nnext")
        for line, keeps in (("db postgres://app:s3cretpw@db:5432/x refused", "@db:5432/x refused"), ("GET /cb?token=s3cretpw&id=7 500", "&id=7 500"),
                            ('{"password":"s3cret\\"pw","status":500}', '"status":500}'), ("Authorization: Bearer s3cretpws3cretpw", "Authorization"),
                            ("run --db-password s3cretpw --port 5", "--port 5"), ('{"m":"{\\"api_key\\":\\"s3cretpw\\",\\"n\\":1}"}', '\\"n\\":1}'),
                            ("Cookie: sid=s3cretpw; a=s3cretpw", "Cookie"), ("<password>s3cretpw</password>", "</password>"), ("PASSWORD='s3cret pw' ok", " ok")):
            out = clean.text(line)
            self.assertNotIn("s3cret", out)
            self.assertNotIn("pw", out.replace("password", ""))
            self.assertIn(keeps, out)
        for line in ("violates constraint pk_orders_customer_identifier", "connection refused at 10.0.0.1:5432", "took 5000ms in charge_card"):
            self.assertEqual(clean.text(line), line)

    def test_code_keeps_ordinary_lines(self):
        self.assertEqual(clean.text("token = read_token()", plain=False), "token = read_token()")
        self.assertEqual(clean.text('password = "hunter22"', plain=False), f'password = "{clean.GONE}"')

    def test_long_lines_are_quick(self):
        start = time.time()
        clean.text("a1-" * 100_000 + "\n" + "token" * 40_000 + "\n" + "x" * 300_000)
        self.assertLess(time.time() - start, 3)


if __name__ == "__main__":
    unittest.main()
