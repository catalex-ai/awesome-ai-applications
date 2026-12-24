"""The background service: the website, and telling customers about changes.
launchd starts it at login and again if it stops."""
import os
import plistlib
import secrets
import subprocess
import sys
import threading
import time
from pathlib import Path

from . import files

LABEL = "co.catalex.appointments"
APP = Path(__file__).resolve().parents[1]


def _file():
    return files.data_dir() / "service.json"


def info():
    return files.read(_file(), {})


def running():
    return time.time() - info().get("seen", 0) < 90


def plist():
    folder = os.environ.get("APPOINTMENTS_LAUNCH_AGENTS") or Path.home() / "Library/LaunchAgents"
    return Path(folder) / f"{LABEL}.plist"


def _launchctl(*words):
    return subprocess.run([os.environ.get("APPOINTMENTS_LAUNCHCTL", "/bin/launchctl"), *words], capture_output=True, text=True)


def enable():
    log = files.data_dir() / "service.log"
    log.touch(mode=0o600)
    path = plist()
    path.parent.mkdir(parents=True, exist_ok=True)
    search = [str(Path.home() / ".local/bin"), "/opt/homebrew/bin", "/usr/local/bin", "/usr/bin", "/bin"]
    content = plistlib.dumps({"Label": LABEL, "ProgramArguments": [sys.executable, str(APP / "main.py"), "serve"], "RunAtLoad": True, "KeepAlive": True, "ThrottleInterval": 10,
                              "EnvironmentVariables": {"PATH": ":".join(search), "APPOINTMENTS_HOME": str(files.home())}, "StandardErrorPath": str(log), "StandardOutPath": str(log)})
    domain = f"gui/{os.getuid()}"
    _launchctl("bootout", f"{domain}/{LABEL}")
    path.write_bytes(content)
    files.write(_file(), info() | {"seen": 0})
    for _ in range(20):  # launchd needs a moment to forget the old one
        done = _launchctl("bootstrap", domain, str(path))
        if done.returncode == 0:
            break
        time.sleep(0.25)
    else:
        raise RuntimeError(f"macOS couldn't start the Appointments service: {done.stderr.strip()}")
    end = time.time() + 15
    while not running() and time.time() < end:
        time.sleep(0.1)


def disable():
    _launchctl("bootout", f"gui/{os.getuid()}/{LABEL}")
    plist().unlink(missing_ok=True)
    if _file().exists():
        files.write(_file(), info() | {"seen": 0})


def _changed():
    marks = []
    for name in ("bookings.json", "undo.json", "known.json", "customers.json", "outbox.json"):
        try:
            marks.append((files.data_dir() / name).stat().st_mtime_ns)
        except OSError:
            marks.append(0)
    return marks


def _lock_mark():
    try:
        return (files.home() / "data/.service.lock").stat().st_ino
    except OSError:
        return None


def serve():
    from . import website
    from .desk import Desk
    from .notify import ACTIVE, Notifier, _load
    with files.lock(files.data_dir() / ".service.lock"):  # one at a time
        token = info().get("token") or secrets.token_urlsafe(32)
        server = website.listen(token)
        files.write(_file(), {"token": token, "port": server.server_port, "seen": time.time()})
        threading.Thread(target=server.serve_forever, daemon=True).start()
        notifier, before, looked, mine = Notifier(Desk()), None, 0, _lock_mark()
        while _lock_mark() == mine:  # its data was deleted, or belongs to a newer install: stop
            try:
                now = _changed()
                # Changes made here are seen at once; edits in Google within a minute.
                if now != before or time.time() - looked > 60 or any(i["state"] in ACTIVE for i in _load()):
                    looked = time.time()
                    notifier.step()
                    before = now
            except Exception as problem:  # keep the website up; try again next round
                print(time.strftime("%F %T"), type(problem).__name__, problem, file=sys.stderr, flush=True)
                time.sleep(20)
            if _lock_mark() != mine:
                break
            files.write(_file(), {"token": token, "port": server.server_port, "seen": time.time()})
            time.sleep(2)
