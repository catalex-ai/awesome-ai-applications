"""Secrets, kept in the macOS Keychain under this agent's own name. Never in a file, a chat or a command line."""
import hashlib
import json
import subprocess

from . import store
from .mcp import Refused

SECURITY = "/usr/bin/security"


def _place(name):
    home = str(store.HOME.resolve())  # two agents may have folders with the same name
    return ["-a", f"{store.HOME.name} {hashlib.sha256(home.encode()).hexdigest()[:12]}", "-s", f"CatalEx agent {name}"]


def load(name):
    done = subprocess.run([SECURITY, "find-generic-password", *_place(name), "-w"], capture_output=True, text=True)
    try:
        return json.loads(bytes.fromhex(done.stdout.strip())) if done.returncode == 0 else None
    except ValueError:
        return None


def save(name, value):
    data = json.dumps(value).encode().hex().encode().hex()  # hex text, so the Keychain gives back exactly what went in
    words = " ".join(f'"{w}"' for w in _place(name))
    # Through standard input, so the secret never shows in the process list.
    subprocess.run([SECURITY, "-i"], input=f"add-generic-password -U {words} -X {data}\n", capture_output=True, text=True)
    if load(name) != value:
        raise Refused("I couldn't save that in your Keychain.")


def forget(name):
    subprocess.run([SECURITY, "delete-generic-password", *_place(name)], capture_output=True)
