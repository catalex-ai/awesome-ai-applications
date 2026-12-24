"""Reminders and scheduled work.

Two kinds of job. "text" sends exact words at a time. "ask" wakes the agent with a
request, and its answer is sent. Both go to the chat that asked for them.

One background service for all agents looks for due jobs each minute:

  python3 clock.py install | remove | status | tick

A run is recorded before it is sent and always sent with the same key, so a crash or a
restart never delivers it twice. If the Mac was off, a job still runs up to GRACE late;
after that it is marked missed and the next one is planned.
"""
import fcntl
import json
import os
import plistlib
import re
import secrets
import shutil
import subprocess
import sys
import time
from datetime import datetime, timedelta
from pathlib import Path
from zoneinfo import ZoneInfo, ZoneInfoNotFoundError

if __package__ in (None, ""):  # run as a file by the background service
    sys.path.insert(0, str(Path(__file__).resolve().parent.parent))
from kit import people, store
from kit.mcp import Refused, tool

LABEL = "co.catalex.apps.clock"
DAYS = ["mon", "tue", "wed", "thu", "fri", "sat", "sun"]
GRACE, TRIES, MOST = 3 * 3600, 5, 40
QUIET = "NOTHING TO SEND"


def local_zone():
    target = os.path.realpath("/etc/localtime")
    return store.setting("timezone") or (target.split("zoneinfo/", 1)[1] if "zoneinfo/" in target else "UTC")


def zone(name):
    try:
        return ZoneInfo(name)
    except (ZoneInfoNotFoundError, ValueError):
        raise Refused(f"I don't know the time zone {name}. Use a name such as Asia/Kolkata.") from None


def day_set(text):
    """'mon-fri', 'tue, thu' or 'daily' as a list of weekday numbers."""
    text = text.lower().strip()
    if text in ("daily", "every day", "everyday"):
        return list(range(7))
    if text in ("weekdays", "workdays"):
        return list(range(5))
    found = set()
    for part in re.split(r"[,\s]+(?:and\s+)?", text):
        ends = [DAYS.index(p[:3]) if p[:3] in DAYS else None for p in part.split("-")]
        if None in ends or len(ends) > 2:
            raise Refused(f"I don't understand the days {text!r}. Try mon-fri or tue,thu.")
        first, last = ends[0], ends[-1]
        found |= {d % 7 for d in range(first, (last if last >= first else last + 7) + 1)}
    return sorted(found)


def following(at, days, zone_name, after):
    """The next time a repeating job is due, on the wall clock of its zone."""
    hour, minute = map(int, at.split(":"))
    tz, wanted = zone(zone_name), day_set(days)
    start = datetime.fromtimestamp(after, tz)
    for ahead in range(9):
        day = (start + timedelta(days=ahead)).date()
        moment = datetime(day.year, day.month, day.day, hour, minute, tzinfo=tz).timestamp()
        if day.weekday() in wanted and moment > after:
            return moment
    raise AssertionError("a week always holds a wanted day")


def add(kind, body, when="", at="", days="", zone_name=""):
    name = zone_name or local_zone()
    tz, now, ref = zone(name), time.time(), people.here()
    if not body.strip() or len(body) > 3000:
        raise Refused("Say what to send, in up to 3000 characters.")
    if bool(when) == bool(at):
        raise Refused("Give either `when` for once, or `at` and `days` to repeat.")
    if when:
        try:
            moment = datetime.fromisoformat(when)
        except ValueError:
            raise Refused("Use a date and time such as 2027-01-05T09:30.") from None
        due = (moment if moment.tzinfo else moment.replace(tzinfo=tz)).timestamp()
        if due <= now:
            raise Refused(f"That is in the past. It is now {datetime.now(tz):%Y-%m-%d %H:%M} in {name}.")
        at = days = None
    else:
        if not re.fullmatch(r"([01]\d|2[0-3]):[0-5]\d", at):
            raise Refused("Use a 24-hour time such as 09:30.")
        days = days or "daily"
        due = following(at, days, name, now)
    with store.change() as db:
        if db.execute("SELECT count(*) FROM kit_jobs WHERE ref=?", (ref,)).fetchone()[0] >= MOST:
            raise Refused(f"This chat already has {MOST} scheduled messages. Remove one first.")
        job = db.execute("INSERT INTO kit_jobs(ref,kind,body,next,at,days,zone,created) VALUES(?,?,?,?,?,?,?,?)",
                         (ref, kind, body.strip(), due, at, days, name, now)).lastrowid
    return line(store.one("SELECT * FROM kit_jobs WHERE id=?", job))


def line(job):
    moment = datetime.fromtimestamp(job["next"], zone(job["zone"]))
    return f"#{job['id']} {moment:%a %Y-%m-%d %H:%M} {job['zone']}{', repeats ' + job['days'] if job['days'] else ''}: {job['body']}"


@tool
def time_now() -> str:
    """The date, weekday and time where the owner is. Call it before working out any date."""
    return f"{datetime.now(zone(local_zone())):%A %Y-%m-%d %H:%M} {local_zone()}"


@tool
def remind(text: str, when: str = "", at: str = "", days: str = "", timezone: str = "") -> str:
    """Send this chat exact words later. Once: when=2027-01-05T09:30. Repeating: at=09:30 and days=mon-fri, "tue,thu" or daily. Check time_now first. Confirm to the person the day and time it returns."""
    return add("text", text, when, at, days, timezone)


@tool
def schedule_work(request: str, when: str = "", at: str = "", days: str = "", timezone: str = "") -> str:
    """Do some work later and send this chat the result, such as a morning brief. Write the request as full instructions to yourself: you won't see this conversation then. Times as in remind."""
    return add("ask", request, when, at, days, timezone)


@tool
def scheduled() -> str:
    """What is planned for this chat, with numbers, and recent ones that didn't arrive."""
    ref = people.here()
    planned = [line(j) for j in store.rows("SELECT * FROM kit_jobs WHERE ref=? ORDER BY next", ref)]
    bad = [f"- {datetime.fromtimestamp(r['due']):%Y-%m-%d %H:%M}: {r['note']}" for r in store.rows(
        "SELECT r.* FROM kit_runs r JOIN kit_jobs j ON j.id=r.job WHERE j.ref=? AND r.state IN ('failed','missed') ORDER BY r.due DESC LIMIT 5", ref)]
    return "\n".join(planned or ["Nothing is planned."]) + ("\nDidn't arrive:\n" + "\n".join(bad) if bad else "")


@tool
def unschedule(number: int) -> str:
    """Cancel a reminder or scheduled work of this chat by its number."""
    with store.change() as db:
        if not db.execute("DELETE FROM kit_jobs WHERE id=? AND ref=?", (number, people.here())).rowcount:
            raise Refused(f"There is no #{number} in this chat.")
    return f"Cancelled #{number}."


# --- The background service

def catalex(*words, text=None, timeout=60):
    program = shutil.which("catalex") or str(Path.home() / ".local/bin/catalex")
    try:
        done = subprocess.run([program, *words, "--json"], input=text, capture_output=True, text=True, timeout=timeout)
        reply = json.loads(done.stdout)
    except (OSError, subprocess.TimeoutExpired, ValueError) as problem:
        raise RuntimeError(f"CatalEx didn't answer ({type(problem).__name__})") from None
    if reply.get("error"):
        raise RuntimeError(f"{reply['error'].get('code', 'FAILED')}: {reply['error'].get('message', '')}"[:300])
    return reply.get("data") or {}


def final_text(result):
    """The agent's last final answer in a `chats send --wait` result."""
    payloads = [e.get("payload") or {} for e in result.get("events") or []]
    answers = [p.get("response") or p for p in payloads]  # CatalEx sends the answer bare or wrapped
    texts = [a["text"] for a in answers if a.get("final") and isinstance(a.get("text"), str)]
    return texts[-1].strip() if texts else ""


def think(agent, job):
    """Run one turn in a private chat of the agent and return what to send."""
    ticket = secrets.token_urlsafe(24)
    with store.change() as db:
        db.execute("DELETE FROM kit_tickets WHERE expires<?", (time.time(),))
        db.execute("INSERT INTO kit_tickets VALUES(?,?,?)", (ticket, job["ref"], time.time() + 900))
    chat = catalex("chats", "create", "--channel", agent["channel"], "--name", "Scheduled")["id"]
    result = catalex("chats", "send", chat, "--wait", timeout=600, text=(
        f"[Scheduled] ticket {ticket}\nFirst call act_for with that ticket. Then do the request below. Your final answer is sent as it is to "
        f"the chat that asked, so write only that message, with no preamble. If there is nothing worth sending, answer exactly {QUIET}.\n\n{job['body']}"))
    text = final_text(result)
    if not text:
        raise RuntimeError("The agent gave no answer")
    return text


def run(agent, job, now):
    due = job["next"]
    with store.change() as db:
        if not db.execute("SELECT 1 FROM kit_jobs WHERE id=? AND next=?", (job["id"], due)).fetchone():
            return "cancelled"
        db.execute("INSERT OR IGNORE INTO kit_runs(job,due,state,updated) VALUES(?,?,'started',?)", (job["id"], due, now))
        record = db.execute("SELECT * FROM kit_runs WHERE job=? AND due=?", (job["id"], due)).fetchone()
        db.execute("UPDATE kit_runs SET tries=tries+1, updated=? WHERE job=? AND due=?", (now, job["id"], due))
    state, note, text = "delivered", "", record["text"] or (job["body"] if job["kind"] == "text" else "")
    try:
        if now - due > GRACE:
            state, note = "missed", "the Mac was off or asleep at the time"
        else:
            if not text:
                text = think(agent, job)
                with store.change() as db:  # keep the words, so a retry sends the same ones
                    db.execute("UPDATE kit_runs SET text=? WHERE job=? AND due=?", (text, job["id"], due))
            if not store.one("SELECT 1 FROM kit_jobs WHERE id=?", job["id"]):  # cancelled while the agent was thinking
                state = "cancelled"
            elif text.strip(" .") == QUIET:
                state = "quiet"
            else:
                sent = catalex("messages", "send", "--agent", agent["id"], "--to", job["ref"], "--text", text,
                               "--idempotency-key", f"job-{agent['id'][:8]}-{job['id']}-{int(due)}")
                state = sent.get("status", "delivered")
                if state in ("failed", "refused"):
                    raise RuntimeError(sent.get("code") or state)
    except RuntimeError as problem:
        note = str(problem)
        state = "failed" if record["tries"] + 1 >= TRIES else "retry"
    with store.change() as db:
        db.execute("UPDATE kit_runs SET state=?, note=?, updated=? WHERE job=? AND due=?", (state, note, now, job["id"], due))
        if state != "retry":
            if job["days"]:
                db.execute("UPDATE kit_jobs SET next=? WHERE id=? AND next=?", (following(job["at"], job["days"], job["zone"], max(now, due)), job["id"], due))
            elif state not in ("failed", "missed"):
                db.execute("DELETE FROM kit_jobs WHERE id=? AND next=?", (job["id"], due))
            else:
                db.execute("UPDATE kit_jobs SET next=? WHERE id=?", (now + 10 * 365 * 86400, job["id"]))  # kept, so `scheduled` can say it failed
        db.execute("DELETE FROM kit_runs WHERE updated<?", (now - 60 * 86400,))
    return state


def tick_home(now=None):
    """Run this agent's due jobs. One runner at a time."""
    now = now or time.time()
    file = store.HOME / "data" / "agent.json"
    if not file.exists():
        return []
    agent = json.loads(file.read_text())
    with open(store.HOME / "data" / "clock.lock", "w") as lock:
        try:
            fcntl.flock(lock, fcntl.LOCK_EX | fcntl.LOCK_NB)
        except OSError:
            return []
        return [(j["id"], run(agent, j, now)) for j in store.rows("SELECT * FROM kit_jobs WHERE next<=? ORDER BY next LIMIT 20", now)]


def registry():
    return Path(os.environ.get("KIT_REGISTRY") or Path.home() / "catalex-agents/.clock.json")


def register(folder):
    file = registry()
    homes = json.loads(file.read_text()) if file.exists() else []
    if str(folder) not in homes:
        file.parent.mkdir(parents=True, exist_ok=True)
        draft = file.with_suffix(".tmp")
        draft.write_text(json.dumps(sorted([*homes, str(folder)]), indent=1))
        draft.replace(file)


def tick():
    file = registry()
    for home in json.loads(file.read_text()) if file.exists() else []:
        script = Path(home) / "kit/clock.py"
        if script.exists():  # each agent in its own process, so one can't hold up the rest
            subprocess.Popen([sys.executable, str(script), "tick-one"], cwd=home, start_new_session=True,
                             stdin=subprocess.DEVNULL, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)


def plist():
    return Path(os.environ.get("KIT_SERVICES") or Path.home() / "Library/LaunchAgents") / f"{LABEL}.plist"


def launchctl(*words):
    return subprocess.run([os.environ.get("KIT_LAUNCHCTL", "/bin/launchctl"), *words], capture_output=True, text=True)


def install():
    """Start the service. It runs a copy kept beside the registry, so removing one agent doesn't stop the others."""
    shared = registry().parent / ".clock"
    if shared.exists():
        shutil.rmtree(shared)
    shutil.copytree(Path(__file__).resolve().parent, shared / "kit", ignore=shutil.ignore_patterns("__pycache__"))
    file, domain = plist(), f"gui/{os.getuid()}"
    file.parent.mkdir(parents=True, exist_ok=True)
    file.write_bytes(plistlib.dumps({
        "Label": LABEL, "ProgramArguments": [sys.executable, str(shared / "kit/clock.py"), "tick"], "RunAtLoad": True,
        "StartInterval": 60, "AbandonProcessGroup": True, "EnvironmentVariables": {"PATH": os.environ.get("PATH", "/usr/bin:/bin"), "KIT_REGISTRY": str(registry())}}))
    launchctl("bootout", f"{domain}/{LABEL}")
    done = launchctl("bootstrap", domain, str(file))
    if done.returncode:
        raise SystemExit(f"The scheduler didn't start: {done.stderr.strip()}")


def main(argv):
    command = argv[0] if argv else ""
    if command == "tick":
        tick()
    elif command == "tick-one":
        for job, state in tick_home():
            print(job, state)
    elif command == "install":
        register(store.HOME)
        install()
    elif command == "remove":
        launchctl("bootout", f"gui/{os.getuid()}/{LABEL}")
        plist().unlink(missing_ok=True)
    elif command == "status":
        print("running" if launchctl("print", f"gui/{os.getuid()}/{LABEL}").returncode == 0 else "not running")
    elif command == "owner-code":
        print(people.owner_code())
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
