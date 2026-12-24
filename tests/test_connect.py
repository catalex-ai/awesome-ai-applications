"""connect.sh against a fake catalex, and the files every connectable app must have."""
import json
import os
import pty
import re
import select
import subprocess
import tarfile
import tempfile
import time
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parents[1]
APPS = sorted(p.parents[1] for p in ROOT.glob("apps/*/agent/app.conf"))
FAKE = r"""#!/bin/sh
printf '%s\n' "$*" >>"$CALLS"
case "$*" in
  "account status"*) echo '{"data":{"state":"active"}}' ;;
  "status --json") echo '{"data":{"configured":true}}' ;;
  "accounts list"*) echo '{"data":{"accounts":[]}}' ;;
  "agents onboard"*) echo '{"state":"onboarded","data":{"agent":{"id":"AG1","native_chat_channel":"CH1"}}}' ;;
  "chats create"*) echo '{"data":{"id":"CHAT1"}}' ;;
  "chats send"*) cat >/dev/null; [ -z "${HANG:-}" ] || { trap '' ALRM; exec perl -e '$SIG{ALRM} = "IGNORE"; sleep 30'; }; [ -n "${SILENT:-}" ] || printf 'Reply message: Hello.\nTurn completed\n' ;;
  "channels add"*share_link*) echo 'Shared link: https://example.test/a/1' ;;
  "channels add"*) echo '  catalex destinations setup ACC1 --whatsapp_personal' >&2 ;;
esac
"""


def conf(app):
    return dict(line.split("=", 1) for line in (app / "agent/app.conf").read_text().splitlines())


class AppFilesTest(unittest.TestCase):
    def test_every_app_is_complete_and_listed(self):
        front = (ROOT / "README.md").read_text()
        for app in (p for p in (ROOT / "apps").iterdir() if p.is_dir()):
            with self.subTest(app.name):
                self.assertTrue((app / "README.md").exists())
                self.assertEqual(front.count(f"(apps/{app.name}/README.md)"), 1)
        for app in APPS:
            with self.subTest(app.name):
                values = conf(app)
                self.assertTrue(all(values[k] for k in ("NAME", "NEEDS", "TRY")))
                self.assertIn(values["PLATFORM"], ("whatsapp", "slack", "googlechat", "share", "app"))
                setup = app / ("SETUP.md" if app.name == "talk-funny" else "SKILL.md")
                self.assertIn("Do you want to connect it to a platform?", setup.read_text())

    def test_agents_cannot_change_their_own_rules(self):
        for app in APPS:
            with self.subTest(app.name):
                rules = json.loads((app / "agent/.claude/settings.json").read_text())["permissions"]
                if conf(app).get("KIT") == "yes":  # everyone's records are in data/, so only the app's own code may open it
                    self.assertTrue({"Read", "Read(./data/**)"} & set(rules["deny"]))
                self.assertTrue({"Edit(./CLAUDE.md)", "Edit(./.claude/**)"} <= set(rules["deny"]) or "Edit" in rules["deny"])
                if conf(app).get("REPO") != "yes":  # one person's files must not be findable from another's chat
                    self.assertFalse({"Glob", "Grep"} & {*conf(app)["TOOLS"].split(","), *rules["allow"]})
                    self.assertEqual(conf(app)["TERMINAL"], "off")
                for rule in rules["allow"]:
                    self.assertNotIn(rule, ("Bash", "Edit", "Write", "Read"))
                    if rule.startswith("mcp__"):
                        self.assertIn(rule.split("__")[1], json.loads((app / "agent/.mcp.json").read_text())["mcpServers"])
                    if rule.startswith("Bash("):
                        script = re.fullmatch(r"Bash\(python3 (\w+\.py):\*\)", rule)
                        self.assertTrue(script and (app / "agent" / script[1]).exists(), rule)

    def test_links_between_documents_work(self):
        for page in [*ROOT.glob("*.md"), *ROOT.glob("apps/*/*.md")]:
            for link in re.findall(r"\]\((?!https?:|#|mailto:)([^)#]+)", page.read_text()):
                self.assertTrue((page.parent / link).exists(), f"{page.relative_to(ROOT)} -> {link}")


class ConnectTest(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        self.calls = self.home / "calls"
        self.calls.touch()
        bin_ = self.home / ".local/bin"
        bin_.mkdir(parents=True)
        for name, text in (("catalex", FAKE), ("claude", "#!/bin/sh\n")):
            (bin_ / name).write_text(text)
            (bin_ / name).chmod(0o755)
        self.env = {"HOME": str(self.home), "PATH": f"{bin_}:/usr/bin:/bin:/usr/sbin:/sbin", "CALLS": str(self.calls), "CONNECT_ANY_COMPUTER": "1", "KIT_LAUNCHCTL": "/usr/bin/true"}

    def run_it(self, *args, **env):
        done = subprocess.run([ROOT / "connect.sh", *map(str, args)], capture_output=True, text=True, env=self.env | env,
                              stdin=subprocess.DEVNULL, timeout=30)
        return done.returncode, done.stdout + done.stderr

    def in_terminal(self, *args, answers):
        """Answer each prompt as a person would, in a real terminal."""
        pid, fd = pty.fork()
        if pid == 0:
            os.execve(ROOT / "connect.sh", ["connect.sh", *args], self.env)
        text, waiting, end = "", list(answers), time.time() + 30
        while time.time() < end:
            if select.select([fd], [], [], 0.2)[0]:
                try:
                    data = os.read(fd, 4096)
                except OSError:
                    break
                if not data:
                    break
                text += data.decode(errors="replace")
            if waiting and waiting[0][0] in text:
                os.write(fd, (waiting.pop(0)[1] + "\n").encode())
        os.close(fd)
        self.assertEqual(waiting, [], text)
        return os.waitstatus_to_exitcode(os.waitpid(pid, 0)[1]), text

    def test_nothing_happens_before_a_yes(self):
        code, text = self.run_it("trip-planner")
        self.assertEqual(code, 3)
        self.assertIn("run this again with --allow", text)
        self.assertEqual(self.calls.read_text(), "")
        self.assertFalse((self.home / "catalex-agents").exists())
        code, text = self.in_terminal("trip-planner", answers=[("[y/N]", "n")])
        self.assertEqual((code, self.calls.read_text()), (0, ""))
        self.assertIn("Nothing was changed", text)

    def test_install_limits_the_agent_then_asks_for_a_platform(self):
        code, text = self.run_it("trip-planner", "--allow")
        self.assertEqual(code, 3, text)
        self.assertIn("Do you want to connect it to a platform?", text)
        self.assertIn("1. WhatsApp (recommended)", text)
        calls = self.calls.read_text()
        self.assertIn("--isolation folder --apply", calls)
        self.assertIn("--approval-mode deny --terminal-access off --sandbox on --command-internet off --builtin-tool-on Read,Edit,Write", calls)
        folder = self.home / "catalex-agents/trip-planner"
        self.assertTrue((folder / ".claude/settings.json").exists())
        self.assertFalse((folder / "app.conf").exists())

    def test_running_again_keeps_notes_and_edits(self):
        self.run_it("task-planner", "--allow", "--platform", "app")
        folder = self.home / "catalex-agents/task-planner"
        (folder / "people/ct_1").mkdir(parents=True)
        (folder / "people/ct_1/tasks.md").write_text("mine")
        (folder / "CLAUDE.md").write_text("edited")
        self.run_it("task-planner", "--allow", "--platform", "app")
        self.assertEqual((folder / "CLAUDE.md").read_text(), "edited")
        self.run_it("task-planner", "--allow", "--platform", "app", "--update")
        self.assertNotEqual((folder / "CLAUDE.md").read_text(), "edited")
        self.assertEqual([p.read_text() for p in folder.glob("CLAUDE.md.backup-*")], ["edited"])
        self.assertEqual((folder / "people/ct_1/tasks.md").read_text(), "mine")

    def test_coding_agents_need_a_repository(self):
        self.assertIn("which git repository", self.run_it("code-reviewer", "--allow")[1])
        self.assertIn("isn't a git repository", self.run_it("code-reviewer", "--allow", "--repo", self.home)[1])
        repo = self.home / "my shop"
        subprocess.run(["git", "init", "-q", repo], check=True)
        code, text = self.run_it("code-reviewer", "--allow", "--repo", repo, "--platform", "app")
        self.assertEqual(code, 0, text)
        self.assertIn(f"--terminal-access on --sandbox on --command-internet off --builtin-tool-on Read,Glob,Grep --add-folder {repo}", self.calls.read_text())

    def test_talk_funny_gets_its_character(self):
        self.run_it("talk-funny", "--allow", "--platform", "app")
        self.assertEqual((self.home / "catalex-agents/talk-funny/SKILL.md").read_text(), (ROOT / "apps/talk-funny/SKILL.md").read_text())
        self.assertIn("agents edit AG1 --model opus", self.calls.read_text())

    def test_a_folder_of_your_own_and_a_web_link(self):
        code, text = self.run_it("--folder", self.home, "--name", "My twin", "--allow", "--platform", "share")
        self.assertEqual(code, 0, text)
        self.assertIn("https://example.test/a/1", text)
        self.assertIn("--name My twin", self.calls.read_text())

    def test_whatsapp_needs_its_own_yes(self):
        code, text = self.in_terminal("trip-planner", answers=[("set it up? [y/N]", "y"), ("Pick a number", "1"), ("Link your number? [y/N]", "y")])
        self.assertEqual(code, 0, text)
        calls = self.calls.read_text()
        self.assertLess(calls.index("--action prepare --value risk_acknowledged=true"), calls.index("destinations setup ACC1 --whatsapp_personal --action link"))
        self.calls.write_text("")
        self.in_terminal("trip-planner", answers=[("set it up? [y/N]", "y"), ("Pick a number", "1"), ("Link your number? [y/N]", "n")])
        self.assertNotIn("whatsapp_personal", self.calls.read_text())

    def test_agents_with_the_kit_start_their_tools(self):
        for app in APPS:
            values = conf(app)
            if values.get("KIT") != "yes":
                continue
            with self.subTest(app.name):
                code, text = self.run_it(app.name, "--allow", "--platform", "app", *(["--repo", ROOT] if values.get("REPO") == "yes" else []))
                self.assertEqual(code, 0, text)
                self.assertRegex(text, r"Owner code: \d{8}")
                folder = self.home / "catalex-agents" / app.name
                self.assertEqual(json.loads((folder / "data/agent.json").read_text()), {"id": "AG1", "channel": "CH1"})
                server = next(iter(json.loads((folder / ".mcp.json").read_text())["mcpServers"].values()))
                asks = [{"jsonrpc": "2.0", "id": 1, "method": "initialize", "params": {}}, {"jsonrpc": "2.0", "id": 2, "method": "tools/list"}]
                done = subprocess.run([server["command"], *server["args"]], cwd=folder, env=self.env | {"CATALEX_CONTACT_REF": "ct_test"}, text=True,
                                      input="\n".join(map(json.dumps, asks)) + "\n", capture_output=True, timeout=20)
                tools = {t["name"]: t for t in json.loads(done.stdout.splitlines()[1])["result"]["tools"]}
                self.assertIn("confirm_owner", tools)
                if values.get("CLOCK") != "yes":  # without the scheduler a reminder would never arrive
                    self.assertFalse({"remind", "schedule_work"} & set(tools))
                named = set(re.findall(r"`([a-z]+_[a-z_]+)`", (folder / "CLAUDE.md").read_text()))
                known = json.dumps(tools) + (folder / "server.py").read_text()  # tools, their arguments and what they return
                self.assertEqual([n for n in named if not n.startswith("relay_") and n not in known], [], "CLAUDE.md names something that doesn't exist")
                self.assertTrue(all(t["description"] for t in tools.values()))
                registry = self.home / "catalex-agents/.clock.json"
                self.assertEqual(values.get("CLOCK") == "yes", registry.exists() and str(folder) in json.loads(registry.read_text()))

    def test_no_reply_is_reported(self):
        code, text = self.run_it("trip-planner", "--allow", "--platform", "app", SILENT="1")
        self.assertEqual(code, 1)
        self.assertIn("didn't answer", text)

    def test_a_reply_that_never_comes_ends_the_wait(self):
        start = time.time()
        code, text = self.run_it("trip-planner", "--allow", HANG="1", CONNECT_WAIT="1")
        self.assertNotEqual(code, 0)
        self.assertIn("didn't answer", text)
        self.assertLess(time.time() - start, 15)

    def test_piped_from_the_internet(self):
        archive = self.home / "apps.tar.gz"
        with tarfile.open(archive, "w:gz") as tar:
            tar.add(ROOT / "connect.sh", "repo-main/connect.sh")
            tar.add(ROOT / "apps/trip-planner", "repo-main/apps/trip-planner")
        done = subprocess.run(["sh", "-s", "--", "trip-planner", "--allow", "--platform", "app"], input=(ROOT / "connect.sh").read_text(),
                              capture_output=True, text=True, cwd=self.home, env=self.env | {"APPS_TARBALL": archive.as_uri()}, timeout=30)
        self.assertEqual(done.returncode, 0, done.stdout + done.stderr)
        self.assertTrue((self.home / "catalex-agents/trip-planner/CLAUDE.md").exists())


if __name__ == "__main__":
    unittest.main()
