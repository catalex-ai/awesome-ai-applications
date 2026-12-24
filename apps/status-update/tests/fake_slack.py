"""A small Slack for the tests: people, channels, direct messages, threads, edits and faults."""
import json
from unittest import mock

from kit import store, web


class FakeSlack:
    def __init__(self, clock):
        self.clock, self.n = clock, 0
        self.users = {"U1": "Priya Shah", "U2": "Sam Roy", "U3": "Lee Park", "U4": "Sam Hill"}
        self.channels = {"C1": ("web-standup", True), "C2": ("random", False)}
        self.rooms, self.down, self.lose, self.blocked, self.calls = {}, False, False, set(), []

    def ts(self):
        self.n += 1
        return f"{self.clock() + self.n / 1000:.6f}"

    def write(self, person, text, thread=None, room=None, **more):
        """A person writes to the app."""
        message = {"ts": self.ts(), "user": person, "text": text, **more}
        if thread:
            message["thread_ts"] = thread
        self.rooms.setdefault(room or f"D{person}", []).append(message)
        return message

    def said(self, room):
        """What the app wrote in a room."""
        return [m["text"] for m in self.rooms.get(room, []) if m.get("bot_id")]

    def ask(self, service, method, url, headers=None, query=None, body=None, form=None, raw=False):
        name, form = url.rsplit("/", 1)[1], form or {}
        self.calls.append(name)
        if self.down:
            raise web.Failed("Slack can't be reached right now.")
        return {"ok": True, **getattr(self, name.replace(".", "_"))(form)}

    def users_list(self, _):
        return {"members": [{"id": i, "name": n.split()[0].lower(), "real_name": n, "profile": {"display_name": n.split()[0]}} for i, n in self.users.items()]
                + [{"id": "B1", "name": "bot", "is_bot": True}, {"id": "U9", "name": "priya", "real_name": "Priya Old", "deleted": True}]}

    def conversations_list(self, _):
        return {"channels": [{"id": i, "name": n, "is_member": m} for i, (n, m) in self.channels.items()]}

    def conversations_open(self, form):
        if form["users"] in self.blocked:
            return {"ok": False, "error": "user_disabled"}
        return {"channel": {"id": "D" + form["users"]}}

    def chat_postMessage(self, form):
        if form["channel"] in self.blocked:
            return {"ok": False, "error": "not_in_channel"}
        message = {"ts": self.ts(), "user": "UBOT", "bot_id": "B1", "text": form["text"], "thread_ts": form.get("thread_ts")}
        self.rooms.setdefault(form["channel"], []).append(message)
        if self.lose:  # Slack took it, the answer got lost
            raise web.Failed("Slack can't be reached right now.")
        return {"channel": form["channel"], "ts": message["ts"]}

    def conversations_history(self, form):
        if form["channel"] in self.blocked:
            return {"ok": False, "error": "channel_not_found"}
        room = self.rooms.get(form["channel"], [])
        found = [dict(m) for m in room if not m.get("thread_ts") and float(m["ts"]) > float(form.get("oldest") or 0)]
        for m in found:
            m["reply_count"] = len([r for r in room if r.get("thread_ts") == m["ts"]])
        return {"messages": found[::-1]}

    def conversations_replies(self, form):
        return {"messages": [m for m in self.rooms[form["channel"]] if form["ts"] in (m["ts"], m.get("thread_ts"))]}


def quick_store(test):
    """The same database without waiting for the disk, so the tests are fast."""
    real = store.connect

    def connect():
        db = real()
        db.execute("PRAGMA synchronous=OFF")
        return db
    patch = mock.patch.object(store, "connect", connect)
    patch.start()
    test.addCleanup(patch.stop)
    test.addCleanup(connect().close)  # held open, so SQLite doesn't tidy up after every call


def answer(text):
    """What `catalex chats send --wait` gives back."""
    return {"events": [{"payload": {"response": {"kind": "message", "text": text, "final": True}}}]}


def read_json(text):
    return json.loads(text[text.index("{\n"):])
