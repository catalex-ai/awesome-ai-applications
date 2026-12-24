import json
import os
import subprocess
import sys
from datetime import timedelta
from pathlib import Path
from unittest.mock import patch

from appointments import files, install, service, settings
from appointments.settings import Invalid
from appointments.terminal import NeedsPerson, Terminal
from tests.base import Case

FAKE = Path(__file__).parent / "fake"
APP = Path(__file__).resolve().parents[1]


class Person(Terminal):
    """Someone at the terminal, with their answers ready."""

    def __init__(self, *answers, interactive=True):
        super().__init__(interactive)
        self.answers, self.said = list(answers), []

    def say(self, text=""):
        self.said.append(text)

    def ask(self, question, default=None, needs=None):
        if not self.interactive:
            return super().ask(question, default, needs)
        self.said.append(question)
        if not self.answers:
            raise AssertionError("Unexpected question: " + question)
        return self.answers.pop(0) or default or ""


class InstallCase(Case):
    business = {"timezone": "Asia/Kolkata", "name": "x"}

    def setUp(self):
        super().setUp()
        (self.home / "data/settings.json").unlink()
        self.state_file = self.home / "fake.json"
        self.put(version="0.1.73", signed_in=False, can_sign_in=True, running=False, agents=[], links=[], scans=True, fail={}, log=[])
        extra = {"PATH": f"{FAKE}:{Path(sys.executable).parent}:/usr/bin:/bin", "HOME": str(self.home), "FAKE_STATE": str(self.state_file), "APPOINTMENTS_BIN": str(self.home / "bin"),
                 "APPOINTMENTS_LAUNCH_AGENTS": str(self.home / "LaunchAgents"), "APPOINTMENTS_LAUNCHCTL": str(FAKE / "launchctl")}
        for patcher in (patch.dict(os.environ, extra), patch.object(service, "running", lambda: True)):
            patcher.start()
            self.addCleanup(patcher.stop)

    def put(self, **state):
        old = json.loads(self.state_file.read_text()) if self.state_file.exists() else {}
        self.state_file.write_text(json.dumps(old | state))

    @property
    def catalex(self):
        return json.loads(self.state_file.read_text())

    def ran(self, *start):
        return [w for w in self.catalex["log"] if w[:len(start)] == list(start)]

    def fresh(self, *answers, **options):
        person = Person(*(answers or ("Sunrise Studio", "", "10am-6pm", "y", "+1 555 010 0200")))
        install.setup(person, {"storage": "file"} | options)
        return person


class SetupTests(InstallCase):
    def test_a_new_mac_from_start_to_finish(self):
        person = self.fresh()
        self.assertEqual(person.answers, [])
        text = "\n".join(person.said)
        self.assertIn("“Message yourself”", text)
        self.assertIn("+15550100200", text)
        self.assertEqual(settings.load()["hours"], ["10:00", "18:00"])
        link = self.catalex["links"][0]
        self.assertEqual([(a["id"], a["entries"]) for a in link["agents"]], [("agent1", ["+15550100000"]), ("agent2", ["+15550100200"])])
        self.assertEqual([a["person_arg"] for a in self.catalex["agents"]], [None, "appointments=--person,--person-details"])
        self.assertIn(["agents", "edit", "agent1", "--delegate-to", "agent2"], self.catalex["log"])
        self.assertTrue((self.home / "LaunchAgents/co.catalex.appointments.plist").exists())
        self.assertTrue(any("ban numbers" in s for s in person.said))

    def test_running_it_again_asks_and_changes_nothing(self):
        self.fresh()
        before = self.catalex
        again = Person()
        install.setup(again, {})
        self.assertEqual((self.catalex["links"], self.catalex["agents"]), (before["links"], before["agents"]))
        self.assertEqual(len(self.ran("destinations")), 2)

    def test_it_continues_after_a_failed_scan(self):
        self.put(scans=False)
        with self.assertRaises(install.SetupProblem) as stopped:
            self.fresh("Sunrise Studio", "", "", "y")
        self.assertIn("connect whatsapp", stopped.exception.fix)
        self.put(scans=True, links=[])
        self.fresh("y", "+15550100200")

    def test_a_link_catalex_drops_is_started_again(self):
        self.put(drops=2)
        self.fresh("Sunrise Studio", "", "", "y", "+15550100200")
        self.assertTrue(self.catalex["links"][0]["linked"])

    def test_a_link_catalex_keeps_dropping_says_what_to_do(self):
        self.put(drops=9)
        with self.assertRaises(install.SetupProblem) as stopped:
            self.fresh("Sunrise Studio", "", "", "y")
        self.assertIn("Close the CatalEx app's window", stopped.exception.fix)

    def test_saying_no_to_the_risk_links_nothing(self):
        with self.assertRaises(install.SetupProblem):
            self.fresh("Sunrise Studio", "", "", "n")
        self.assertEqual(self.catalex["links"], [])

    def test_other_ai_providers_stay_on(self):
        self.put(providers=["codex"], local=True)
        self.fresh("y", "Sunrise Studio", "", "", "y", "+15550100200")
        self.assertIn("claude,codex", self.ran("setup")[0])

    def test_problems_name_one_fix(self):
        for change, words in [({"can_sign_in": False}, "trust this Mac"), ({"version": "0.1.40"}, "catalex update"), ({"fail": {"agents onboard": "PROVIDER_NOT_READY"}}, "appointments setup")]:
            with self.subTest(words=words):
                self.setUp()
                self.put(**change)
                with self.assertRaises(install.SetupProblem) as stopped:
                    self.fresh("Sunrise Studio", "", "", "y", "+15550100200")
                self.assertIn(words, stopped.exception.fix)

    def test_without_a_person_it_stops_and_says_what_it_needs(self):
        nobody = Person(interactive=False)
        with self.assertRaisesRegex(NeedsPerson, "claude auth login"):
            install.setup(nobody, {})
        Path(str(self.state_file) + ".claude").touch()
        with self.assertRaisesRegex(NeedsPerson, "business name"):
            install.setup(nobody, {})
        with self.assertRaisesRegex(NeedsPerson, "connect google"):
            install.setup(nobody, {"name": "Sunrise Studio"})
        with self.assertRaisesRegex(NeedsPerson, "ban numbers.*! ~/.local/bin/appointments connect whatsapp"):
            install.setup(nobody, {"storage": "file"})
        install.step_whatsapp(nobody, {"accept_risk": True})
        with self.assertRaisesRegex(NeedsPerson, "test-number"):
            install.setup(nobody, {})
        install.setup(nobody, {"test_number": "+15550100200"})

    def test_a_profile_from_claude(self):
        profile = self.home / "profile.json"
        profile.write_text(json.dumps({"name": "Rao Music", "booking-word": "lesson", "services": [{"name": "Piano", "price": "$40"}], "hours": "10:00-20:00"}))
        install.step_business(Person(interactive=False), {"profile": str(profile)})
        self.assertEqual(settings.load()["services"], [{"name": "Piano", "price": "$40"}])
        profile.write_text('{"name": "Rao Music", "commands": "rm"}')
        with self.assertRaises(install.SetupProblem):
            install.step_business(Person(interactive=False), {"profile": str(profile)})


class SharedNumberTests(InstallCase):
    """The number is already linked and other agents use it."""

    def setUp(self):
        super().setUp()
        self.put(signed_in=True, running=True, links=[{"id": "acc", "linked": True, "own": "15550100000", "agents": [
            {"id": "mine", "name": "Notes", "entries": ["+15550100000", "+15550100055"]}, {"id": "other", "name": "Family", "entries": ["+15550100066"]}]}])

    def test_the_own_chat_moves_only_after_a_yes_and_can_go_back(self):
        with self.assertRaises(install.SetupProblem):
            self.fresh("Sunrise Studio", "", "", "y", "n")
        self.assertEqual(len(self.catalex["links"][0]["agents"]), 2, "nothing changed")
        person = self.fresh("y", "y", "+15550100200")
        self.assertTrue(any("“Notes” answers now" in s for s in person.said))
        agents = {a["id"]: a["entries"] for a in self.catalex["links"][0]["agents"]}
        self.assertEqual(agents, {"mine": ["+15550100055"], "other": ["+15550100066"], "agent1": ["+15550100000"], "agent2": ["+15550100200"]})
        install.uninstall(Person("y", "n"), {})
        agents = {a["id"]: a["entries"] for a in self.catalex["links"][0]["agents"]}
        self.assertEqual(agents, {"mine": ["+15550100055", "+15550100000"], "other": ["+15550100066"]})
        self.assertTrue((self.home / "data/settings.json").exists())

    def test_test_number_rules(self):
        self.fresh("Sunrise Studio", "", "", "y", "y", "+15550100200")
        for number, words in [("+15550100000", "your own number"), ("+15550100066", "Family"), ("98765", "country code")]:
            with self.subTest(number=number), self.assertRaisesRegex(Invalid, words):
                install.set_test_number(number)
        link = self.catalex["links"]
        link[0]["agents"][3]["entries"].append("+91*")
        self.put(links=link)
        install.set_test_number("+15550100201")
        self.assertEqual(self.catalex["links"][0]["agents"][3]["entries"], ["+91*", "+15550100201"], "the owner's own additions stay")

    def test_stop_and_start_touch_only_the_customer_agent(self):
        self.fresh("Sunrise Studio", "", "", "y", "y", "+15550100200")
        self.put(log=[])
        install.stop()
        self.assertEqual([a.get("answers") for a in self.catalex["links"][0]["agents"]], [None, None, None, "answers=owner"])
        self.assertEqual(self.ran("stop"), [])
        install.start(lambda _: None)
        self.assertEqual(self.catalex["links"][0]["agents"][3]["answers"], "answers=everyone")

    def test_linking_again_keeps_everyone(self):
        self.fresh("Sunrise Studio", "", "", "y", "y", "+15550100200")
        links = self.catalex["links"]
        links[0]["linked"] = False
        self.put(links=links)
        install.step_whatsapp(Person("y"), {})
        after = self.catalex["links"]
        self.assertEqual((len(after), after[0]["linked"], after[0]["agents"][3]["entries"]), (1, True, ["+15550100200"]))
        self.put(links=[])
        install.step_whatsapp(Person("y"), {})
        install.step_test_number(Person(), {})
        self.assertEqual([a["entries"] for a in self.catalex["links"][0]["agents"]], [["+15550100000"], ["+15550100200"]])

    def test_stop_and_start_without_a_test_number(self):
        self.fresh("Sunrise Studio", "", "", "y", "y", "")
        install.stop()
        self.assertFalse((self.home / "LaunchAgents/co.catalex.appointments.plist").exists())
        links = self.catalex["links"]
        links[0]["agents"].append({"id": "agent2", "entries": ["+91*"]})
        self.put(links=links)
        install.stop()
        install.start(lambda _: None)
        self.assertEqual(self.catalex["links"][0]["agents"][-1]["answers"], "answers=everyone")

    def test_status_names_a_fix_for_every_problem(self):
        self.fresh("Sunrise Studio", "", "", "y", "y", "+15550100200")
        self.assertEqual([c["what"] for c in install.status() if not c["ok"]], [])
        self.put(running=False)
        broken = [c for c in install.status() if not c["ok"]]
        self.assertTrue(broken and all(c["fix"] for c in broken))


class GoogleSwitchTests(InstallCase):
    def test_another_google_account_changes_nothing(self):
        from appointments import gcal
        self.fresh()
        install.remember(storage="google", calendar="old")
        with patch.object(gcal.GoogleStore, "make_calendar", side_effect=gcal.CalendarHidden), patch.object(gcal, "keychain_save") as saved:
            with self.assertRaisesRegex(install.SetupProblem, "can't see the calendar"):
                install.use_google({"refresh_token": "r"})
        saved.assert_not_called()
        self.assertEqual(install.record()["calendar"], "old")

    def test_bookings_come_along_once(self):
        from appointments import gcal
        from appointments.store import FileStore
        self.fresh()
        FileStore().insert({"id": "b1", "kind": "booking", "status": "confirmed", "mode": "times", "customer": "c1", "name": "A", "start": "2099-01-05T10:00:00+05:30", "end": "2099-01-05T10:30:00+05:30"})
        google = FileStore(self.home / "google.json")
        google.make_calendar = lambda zone: "cal"
        with patch.object(gcal, "GoogleStore", lambda *a: google), patch.object(gcal, "keychain_save"), patch("appointments.desk.AHEAD", timedelta(days=36500)):
            install.use_google({"refresh_token": "r"})
            files.write(files.data_dir() / "install.json", install.record() | {"storage": "file"})
            install.use_google({"refresh_token": "r"})
        self.assertEqual(list(files.read(self.home / "google.json", {})), ["b1"])
        self.assertEqual((install.record()["storage"], install.record()["calendar"]), ("google", "cal"))


class CommandTests(InstallCase):
    def command(self, *words):
        done = subprocess.run([sys.executable, str(APP / "main.py"), *words], capture_output=True, text=True, stdin=subprocess.DEVNULL, env=os.environ, timeout=60)
        return done.returncode, done.stdout + done.stderr

    def test_settings_through_the_command(self):
        settings.save(settings.merge(settings.defaults(), {"name": "S", "days": "daily", "timezone": "UTC"}))
        self.assertEqual(self.command("set", "duration", "45")[0], 0)
        self.assertEqual(json.loads(self.command("settings", "--json")[1])["duration"], "45")
        code, text = self.command("set", "duration", "forever")
        self.assertEqual((code, "whole number" in text), (1, True))
        from appointments.desk import Desk
        from datetime import datetime, timedelta, timezone
        day = (datetime.now(timezone.utc) + timedelta(days=2)).date()
        Desk().create("Asha", f"{day}T16:00")
        code, text = self.command("set", "hours", "9:00-12:00")
        self.assertEqual((code, "Asha" in text, "--yes" in text), (3, True, True))
        self.assertEqual(self.command("set", "hours", "9:00-12:00", "--yes")[0], 0)
        self.assertIn("Asha", self.command("bookings")[1])

    def test_setup_by_claude_reports_what_it_waits_for(self):
        code, text = self.command("setup", "--name", "S")
        self.assertEqual(code, 3)
        self.assertIn("Waiting for you", text)
