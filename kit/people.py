"""Who is in this chat, decided by CatalEx and not by what anyone types.

CatalEx starts an agent's tools with CATALEX_CONTACT_REF set to the chat's reference. In
a direct chat that is one person. In a group or a Slack thread it is the whole
conversation, so treat it as "this chat".

The owner proves who they are once per chat with a code printed at setup.
"""
import hmac
import os
import re
import secrets
import time

from . import store
from .mcp import Refused, tool

_acting = None  # set for a scheduled run, see act_for
OWNER_TRIES = 5


def here():
    """This chat's reference."""
    ref = _acting or os.environ.get("CATALEX_CONTACT_REF", "")
    if not re.fullmatch(r"[A-Za-z0-9_-]{1,120}", ref):
        raise Refused("I can't tell which chat this is, so I haven't opened or saved anything.")
    return ref


def is_owner():
    return store.one("SELECT 1 FROM kit_owner WHERE ref=?", here()) is not None


def need_owner():
    if not is_owner():
        raise Refused("Only the owner can do that. If you are the owner, send me the owner code from setup.")


def owner_code():
    """The code that makes a chat the owner's. Shown by setup, never by a tool."""
    code = store.setting("owner_code")
    if not code:
        code = f"{secrets.randbelow(10**8):08d}"
        store.setting("owner_code", code)
    return code


@tool
def confirm_owner(code: str) -> str:
    """When someone sends the 8-digit owner code, make this chat the owner's. Never ask for it unless they say they are the owner."""
    ref, now, expected = here(), time.time(), owner_code()
    with store.change() as db:
        db.execute("DELETE FROM kit_tries WHERE at<?", (now - 3600,))
        tries = db.execute("SELECT count(*) FROM kit_tries").fetchone()[0]
        good = tries < OWNER_TRIES and hmac.compare_digest(re.sub(r"\D", "", code).encode(), expected.encode())
        if good:
            db.execute("INSERT OR IGNORE INTO kit_owner(ref) VALUES(?)", (ref,))
            db.execute("DELETE FROM kit_settings WHERE name='owner_code'")  # one use
        else:
            db.execute("INSERT INTO kit_tries(at) VALUES(?)", (now,))
    if tries >= OWNER_TRIES:
        raise Refused("Too many wrong codes. Try again in an hour.")
    if not good:
        raise Refused("That isn't the owner code.")
    return "This chat is now the owner's."


@tool
def act_for(ticket: str) -> str:
    """Only for a message that starts with [Scheduled]: pass its ticket before anything else, so you work with the right chat's data."""
    global _acting
    row = store.one("SELECT ref FROM kit_tickets WHERE ticket=? AND expires>?", ticket, time.time())
    if not row:
        raise Refused("That ticket isn't valid.")
    with store.change() as db:
        db.execute("DELETE FROM kit_tickets WHERE ticket=?", (ticket,))
    _acting = row["ref"]
    return "Ready."
