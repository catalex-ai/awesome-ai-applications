"""The catalex command, as JSON."""
import json
import os
import shutil
import subprocess
from pathlib import Path

WHATSAPP = "whatsapp_personal"


class CatalexError(Exception):
    def __init__(self, code, message, data=None):
        super().__init__(message)
        self.code, self.data = code, data


def binary():
    return shutil.which("catalex") or next((str(p) for p in [Path.home() / ".local/bin/catalex"] if p.exists()), None)


def run(*words, timeout=90):
    """The command's data. A failure raises CatalexError with CatalEx's code."""
    program = binary()
    if not program:
        raise CatalexError("NOT_INSTALLED", "CatalEx isn't installed.")
    try:
        done = subprocess.run([program, *words, "--json"], capture_output=True, text=True, timeout=timeout, stdin=subprocess.DEVNULL)
    except subprocess.TimeoutExpired:
        raise CatalexError("TIMEOUT", "CatalEx didn't answer in time.") from None
    except OSError as problem:
        raise CatalexError("NOT_INSTALLED", f"CatalEx can't start: {problem.strerror}.") from None
    try:
        reply = json.loads(done.stdout)
    except ValueError:
        raise CatalexError("NO_ANSWER", (done.stderr.strip().splitlines() or ["CatalEx gave no answer."])[-1][:300]) from None
    error = reply.get("error")
    if error or not reply.get("ok", done.returncode == 0):
        error = error or {}
        raise CatalexError(error.get("code", "FAILED"), error.get("message", "CatalEx refused that."), reply.get("data"))
    return reply.get("data") or {}


def interactive(*words):
    """Run with the person's own terminal, such as for a QR code."""
    program = binary()
    if not program:
        raise CatalexError("NOT_INSTALLED", "CatalEx isn't installed.")
    return subprocess.run([program, *words], env=os.environ).returncode == 0
