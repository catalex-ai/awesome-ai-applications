import os
import subprocess
from pathlib import Path

from tests.test_install import APP, InstallCase as _Case


class ScriptTests(_Case):
    def test_install_and_update_keep_data(self):
        home = self.home / "with space's"
        env = os.environ | {"APPOINTMENTS_HOME": str(home), "APPOINTMENTS_SOURCE": str(APP), "PATH": os.environ["PATH"] + ":" + str(Path(os.environ.get("REAL_UV", "/opt/homebrew/bin/uv")).parent),
                            "UV_CACHE_DIR": os.environ.get("UV_CACHE_DIR", str(self.home / "uv"))}
        go = lambda *w: subprocess.run(["sh", str(APP / "install.sh"), *w], env=env, capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=110)
        first = go("--no-setup")
        self.assertEqual(first.returncode, 0, first.stdout + first.stderr)
        command = [str(self.home / "bin/appointments")]
        self.assertEqual(subprocess.run([*command, "--version"], env=env, capture_output=True, text=True).stdout.strip(), "1.0.0")
        (home / "data").mkdir(exist_ok=True)
        (home / "data/settings.json").write_text('{"name": "Kept"}')
        (home / "app/stale").write_text("x")
        self.assertEqual(go("--no-setup").returncode, 0)
        self.assertFalse((home / "app/stale").exists())
        self.assertIn("Kept", subprocess.run([*command, "settings"], env=env, capture_output=True, text=True).stdout)
        self.assertEqual([p.name for p in home.glob(".install*")], [])
        # The person's own order of programs decides which catalex runs.
        (self.home / ".local/bin").mkdir(parents=True)
        other = self.home / ".local/bin/catalex"
        other.write_text("#!/bin/sh\ntouch \"$FAKE_STATE.wrong\"\n")
        other.chmod(0o755)
        subprocess.run([*command, "status"], env=env, capture_output=True)
        self.assertFalse(Path(str(self.state_file) + ".wrong").exists())
