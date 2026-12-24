"""Tell customers about changes the owner made: one message per person, sent by
the customer agent in that person's own chat."""
import secrets
from datetime import timedelta

from . import catalex, files
from .catalex import CatalexError
from .desk import AHEAD, state
from .store import moment

SETTLE = 10            # seconds a change must stand still, so a quick correction is one message
SPACING = 4            # seconds between people
GIVE_UP = 30 * 60      # seconds without an outcome before the owner hears about it
ACTIVE = ("waiting", "sending", "sent", "direct", "direct_sent")
# CatalEx couldn't take the message now; the same message is tried again.
TRY_AGAIN = {"TIMEOUT", "NO_ANSWER", "NOT_INSTALLED", "DELEGATE_ROUTE_UNAVAILABLE", "CONNECTION_FAILED", "UNAVAILABLE"}


def _path():
    return files.data_dir() / "outbox.json"


def _load():
    return files.read(_path(), [])


def install():
    return files.read(files.data_dir() / "install.json", {})


def service_running():
    import time
    return time.time() - files.read(files.data_dir() / "service.json", {}).get("seen", 0) < 90


def recent():
    words = {"told": "told", "failed": "not told", "unreachable": "can't be messaged: they have never written to this number"}
    return [{"name": i["name"], "changes": i["sentences"], "result": words.get(i["state"], "being told now")} for i in reversed(_load()[-30:])]


def unreported_failures():
    with files.lock(files.data_dir() / ".outbox.lock"):
        items, found = _load(), []
        for item in items:
            if item["state"] == "failed" and not item.get("reported"):
                item["reported"] = True
                found.append(item["name"])
        if found:
            files.write(_path(), items)
        return found


class Notifier:
    def __init__(self, desk, run=catalex.run):
        self.desk, self.run = desk, run
        self.last_sent = None

    def step(self):
        """One round: notice changes, then move every message forward."""
        with files.lock(files.data_dir() / ".outbox.lock"):
            items = self._notice(_load())
            files.write(_path(), items[-300:])
        for item in [i for i in items if i["state"] in ACTIVE]:
            self._advance(item)

    def _seconds(self):
        return self.desk.now().timestamp()

    def _notice(self, items):
        with self.desk.open() as desk:
            now, known, people = desk.now(), desk.known(), desk.people
            changes = {}
            for booking in desk.store.between(now - timedelta(days=1), now + AHEAD, cancelled=True):
                sentence = desk.news(booking, known)
                if sentence:
                    changes.setdefault(people.current(booking["customer"]), []).append((booking, sentence))
            # A change that was taken back before anyone heard needs no message.
            items = [i for i in items if i["state"] != "waiting" or i["customer"] in changes]
            for customer, found in changes.items():
                found.sort(key=lambda x: moment(x[0]["start"]))
                states = {b["id"]: state(b) for b, _ in found}
                last = next((i for i in reversed(items) if i["customer"] == customer), None)
                if last and last["states"] == states and last["state"] != "told":
                    continue
                if last and last["state"] == "waiting":
                    items.remove(last)
                record = people.get(customer)
                items.append({"id": secrets.token_hex(12), "customer": customer, "name": found[0][0].get("name", ""), "ref": record.get("ref"),
                              "states": states, "was": {b["id"]: known.get(b["id"]) for b, _ in found}, "sentences": [s for _, s in found],
                              "state": "waiting" if record.get("ref") else "unreachable", "since": now.timestamp()})
        return items

    def _save(self, item, **changes):
        item |= changes
        with files.lock(files.data_dir() / ".outbox.lock"):
            files.write(_path(), [item | {"reported": i.get("reported", False)} if i["id"] == item["id"] else i for i in _load()])

    def _advance(self, item):
        with self.desk.open():
            now = self._seconds()
        if item["state"] == "waiting":
            if now - item["since"] < SETTLE or (self.last_sent and now - self.last_sent < SPACING):
                return
            self.last_sent = now
            # Claimed before sending: from here a chat won't announce it as well.
            if not self._claim(item):
                return
        if item["state"] in ("sending", "direct"):
            self._send(item, now)
        if item["state"] in ("sent", "direct_sent"):
            self._follow(item, now)

    def _claim(self, item):
        """Mark the changes as told, unless the customer heard them meanwhile."""
        with self.desk.open() as desk:
            known, fresh = desk.known(), {}
            for booking_id, told in item["states"].items():
                booking = desk.store.get(booking_id)
                if booking and state(booking) == told and desk.news(booking, known):
                    fresh[booking_id] = told
            if fresh != item["states"]:
                with files.lock(files.data_dir() / ".outbox.lock"):
                    files.write(_path(), [i for i in _load() if i["id"] != item["id"]])
                return False
            # On disk first: after a crash the same message is sent again under
            # the same key, and CatalEx delivers it once.
            self._save(item, state="sending", started=self._seconds())
            desk.set_known(fresh)
        return True

    def _send(self, item, now):
        ids = install()
        try:
            if item["state"] == "sending":
                text = ("The business changed this customer's bookings, and they don't know yet. Message them now, in one short and friendly message in your usual voice. "
                        "Say exactly this news: " + " ".join(item["sentences"]) + " If it was moved or cancelled, offer to find another time. "
                        "Don't ask them to confirm, and don't mention this request.")
                done = self.run("delegations", "send", ids["owner_agent"], "--to", item["ref"], "--text", text, "--idempotency-key", "appointments-" + item["id"])
                self._save(item, state="sent", message=done["delegation_id"])
            else:
                done = self.run("messages", "send", "--agent", ids["customer_agent"], "--to", item["ref"], "--text", " ".join(item["sentences"]), "--idempotency-key", "appointments-direct-" + item["id"])
                self._save(item, state="direct_sent", message=done.get("send_id") or done.get("id"))
                self._direct_result(item, done)
        except CatalexError as problem:
            if problem.code in TRY_AGAIN and now - item["started"] < GIVE_UP:
                return
            if item["state"] == "sending" and problem.code not in TRY_AGAIN:
                # Refused, so nothing went out: send the plain sentence instead.
                self._save(item, state="direct", why=problem.code)
            else:
                self._fail(item, problem.code)
        except KeyError:
            self._fail(item, "NOT_SET_UP")

    def _follow(self, item, now):
        ids = install()
        try:
            if item["state"] == "sent":
                seen = self.run("delegations", "status", ids["owner_agent"], item["message"])
                status, sent = seen.get("status"), seen.get("messages_sent") or 0
                if status == "turn_done" and (sent or seen.get("messages_held")):
                    self._save(item, state="told")
                elif status in ("turn_done", "held", "failed"):
                    if sent or seen.get("messages_held"):
                        self._save(item, state="told")
                    else:
                        self._save(item, state="direct", why=seen.get("code") or status)
                elif now - item["started"] > GIVE_UP:
                    # It may still arrive, so a second message could repeat it.
                    self._fail(item, "NO_OUTCOME", heard=True)
            elif item.get("message"):
                self._direct_result(item, self.run("messages", "status", "--agent", ids["customer_agent"], item["message"]))
        except CatalexError as problem:
            if item["state"] == "direct_sent" and problem.data and problem.data.get("status") in ("failed", "refused"):
                self._fail(item, problem.code)
            elif now - item["started"] > GIVE_UP:
                self._fail(item, problem.code, heard=True)

    def _direct_result(self, item, seen):
        if seen.get("status") == "delivered":
            self._save(item, state="told")
        elif seen.get("status") in ("failed", "refused"):
            self._fail(item, seen.get("code") or seen["status"])

    def _fail(self, item, why, heard=False):
        """Not told: the change is news again when they next write."""
        if not heard:
            with self.desk.open() as desk:
                known = desk.known()
                desk.set_known({b: item["was"][b] for b, told in item["states"].items() if known.get(b) == told})
        self._save(item, state="failed", why=why)
