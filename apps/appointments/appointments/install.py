"""Set up, connect, start, stop and remove. Every step looks first, so running
it again continues where it stopped."""
import json
import os
import shutil
import subprocess
import sys
import tempfile
import time
import urllib.request
from pathlib import Path

from . import catalex, files, gcal, keyfile, service, settings
from .catalex import WHATSAPP, CatalexError
from .settings import Invalid
from .terminal import NeedsPerson

APP = Path(__file__).resolve().parents[1]
NEEDED = (0, 1, 73)
CLAUDE_INSTALLER, CATALEX_INSTALLER = "https://claude.ai/install.sh", "https://docs.catalex.co/install.sh"
OWNER_NAME, CUSTOMER_NAME = "Appointments (you)", "Appointments (customers)"


class SetupProblem(Exception):
    def __init__(self, what, fix):
        super().__init__(what)
        self.fix = fix


def record():
    return files.read(files.data_dir() / "install.json", {})


def remember(**changes):
    with files.lock(files.data_dir() / ".install.lock"):
        saved = {k: v for k, v in (record() | changes).items() if v is not None}
        files.write(files.data_dir() / "install.json", saved)
        return saved


# --- programs

def _run_installer(url, *flags, shell="sh"):
    with tempfile.TemporaryDirectory() as folder:
        script = Path(folder) / "install.sh"
        try:
            with urllib.request.urlopen(url, timeout=60) as reply:
                script.write_bytes(reply.read())
        except OSError:
            return False
        return subprocess.run([shell, str(script), *flags], stdin=subprocess.DEVNULL).returncode == 0


def claude_program():
    local = Path.home() / ".local/bin/claude"
    return shutil.which("claude") or (str(local) if local.exists() else None)


def claude_signed_in():
    program = claude_program()
    if not program:
        return False
    done = subprocess.run([program, "auth", "status"], capture_output=True, text=True, stdin=subprocess.DEVNULL, timeout=60)
    try:
        return json.loads(done.stdout).get("loggedIn") is True
    except ValueError:
        return done.returncode == 0


def step_claude(term, options):
    if not claude_program():
        term.say("  Installing Claude Code…")
        if not _run_installer(CLAUDE_INSTALLER, shell="bash") or not claude_program():
            raise SetupProblem("Claude Code couldn't be installed.", "Install it from https://claude.com/claude-code, then run: appointments setup")
    if not claude_signed_in():
        if not term.interactive:
            raise NeedsPerson("Sign in to Claude Code: in a terminal, run  claude auth login")
        term.say("  Sign in to Claude in the browser window that opens.")
        subprocess.run([claude_program(), "auth", "login"])
        if not claude_signed_in():
            raise SetupProblem("Claude Code isn't signed in yet.", "Run: claude auth login   then: appointments setup")
    return "Claude Code is ready"


def catalex_version():
    done = subprocess.run([catalex.binary(), "version"], capture_output=True, text=True, timeout=60)
    digits = "".join(c if c.isdigit() or c == "." else " " for c in done.stdout).split()
    return tuple(int(x) for x in digits[0].split(".")[:3]) if digits else (0,)


def step_catalex(term, options):
    if not catalex.binary():
        term.say("  Installing CatalEx, which connects your agents to WhatsApp…")
        if not _run_installer(CATALEX_INSTALLER, "--yes", "--no-open", "--no-agent", "--no-setup") or not catalex.binary():
            raise SetupProblem("CatalEx couldn't be installed.", "Check your internet connection, then run: appointments setup")
    if catalex_version() < NEEDED:
        raise SetupProblem("Your CatalEx is too old for Appointments.", "Run: catalex update   then: appointments setup")
    return "CatalEx is installed"


def catalex_state():
    try:
        return catalex.run("status")
    except CatalexError:
        return {}


def catalex_ready(state):
    return bool(state.get("configured")) and state.get("mode") == "connect" and (state.get("health") or {}).get("state") == "healthy"


def step_sign_in(term, options):
    state = catalex_state()
    if state.get("configured") and state.get("mode") == "connect":
        if not catalex_ready(state):
            term.say("  Starting CatalEx…")
            try:
                catalex.run("start", timeout=240)
            except CatalexError as problem:
                raise SetupProblem(f"CatalEx didn't start: {problem}", "Run: catalex doctor --fix   then: appointments setup") from None
        if "claude" not in ((state.get("settings") or {}).get("native_providers") or ["claude"]):
            raise SetupProblem("CatalEx isn't set up to use Claude Code yet.", "In the CatalEx app, open Settings, Providers and turn on Claude Code. Then run: appointments setup")
        return "CatalEx is signed in and running"
    if state.get("configured") and not (term.interactive and term.yes("  CatalEx here isn't connected to CatalEx Cloud, which WhatsApp needs. Connect it?", True)):
        raise NeedsPerson("CatalEx on this Mac isn't connected to CatalEx Cloud, which WhatsApp needs. Ask first, then run: catalex setup --preset cloud --native-providers claude --start --no-launch")
    term.say("  Sign in to CatalEx with Google in the browser window that opens.")
    providers = (state.get("settings") or {}).get("native_providers") or []
    catalex.interactive("setup", "--preset", "cloud", "--native-providers", ",".join(sorted({"claude", *providers})), "--start", "--no-launch")
    if not catalex_ready(catalex_state()):
        raise SetupProblem("CatalEx isn't signed in yet.", "If it asked you to trust this Mac, do that on a device that's already signed in. Then run: appointments setup")
    return "CatalEx is signed in and running"


# --- the business

def _ask_setting(term, key, question, default=None):
    while True:
        try:
            return settings.parse(key, term.ask(question, default, needs="The business name is missing. Give it with --name, or a whole profile with --profile FILE."))
        except Invalid as problem:
            term.say(f"  {problem}")


def step_business(term, options):
    current, changes = settings.load(), {}
    if options.get("profile"):
        try:
            changes = json.loads(Path(options["profile"]).read_text(encoding="utf8"))
        except (OSError, ValueError):
            raise SetupProblem("I couldn't read that profile file.", "It must be JSON, such as {\"name\": \"Sunrise Studio\"}.") from None
    changes |= {k: options[k] for k in ("name", "days", "hours") if options.get(k)}
    if not changes and not current["name"]:
        changes["name"] = _ask_setting(term, "name", "  What's your business called?")
        changes["days"] = settings.show("days", _ask_setting(term, "days", "  Which days are you open?", "mon-fri"))
        changes["hours"] = settings.show("hours", _ask_setting(term, "hours", "  What hours?", "9:00-17:00"))
    if changes:
        try:
            current = settings.merge(current, changes)
        except Invalid as problem:
            raise SetupProblem(str(problem), "Correct it, then run setup again.") from None
        settings.save(current)
    if not current["name"]:
        raise SetupProblem("The business has no name yet.", "Run: appointments set name \"Your business\"")
    return f"{current['name']}: {settings.show('days', current['days'])}, {settings.show('hours', current['hours'])}"


# --- where bookings live

def connect_google(term, client=None, new_key=False, new_calendar=False):
    """Get a key if none is given, sign in, make the calendar, bring bookings over.
    Signing in again uses the same key: Google may hide the calendar from another."""
    downloaded = None
    if client is None and not new_key and record().get("storage") == "google":
        client = gcal.keychain_load()
    if client is None:
        since = time.time() - 5
        term.say("""
  Google Calendar needs a private key that only you hold. It takes a minute:
    1. On the Google page that opens, tick “I agree” and choose Continue.
    2. Choose Download JSON.
  I'll pick the file up from Downloads by myself. You can also drag it into
  this window and press Return. Type skip to keep bookings on this Mac.
""")
        subprocess.run(["open", keyfile.SETUP_PAGE], capture_output=True)
        found = keyfile.wait(since, term.say, term.source)
        if not found:
            return False
        client, downloaded = found
    term.say("  Got the key. Now sign in to Google in the browser window that opens.")
    try:
        data = gcal.sign_in(client, say=term.say)
    except gcal.SignInFailed as problem:
        fix = "Run: appointments connect google   or: appointments setup --storage file"
        term.say(f"  {problem}")
        # Google shows such a refusal only in the browser, so only the person knows.
        if not term.interactive or not term.yes("  Did Google's page show an error about access? I can ask for full calendar access instead."):
            raise SetupProblem(str(problem), fix) from None
        try:
            data = gcal.sign_in(client, gcal.WIDE, say=term.say)
        except gcal.SignInFailed as again:
            raise SetupProblem(str(again), fix) from None
    use_google(data, new_calendar)
    if downloaded:
        downloaded.unlink(missing_ok=True)  # it's in the Keychain now
    return True


def use_google(data, new_calendar=False):
    """Switch to Google: recent and coming bookings come along, all or nothing."""
    from .desk import AHEAD, Desk
    from .store import Conflict, FileStore, Unavailable
    from datetime import timedelta
    try:
        with Desk().open() if record().get("storage") != "google" else Desk(FileStore()).open() as desk:
            store = gcal.GoogleStore(data, None if new_calendar else record().get("calendar"))
            calendar = store.make_calendar(desk.settings["timezone"])
            if record().get("storage") != "google":
                for booking in FileStore().between(desk.now() - timedelta(days=7), desk.now() + AHEAD, cancelled=True):
                    try:
                        store.insert(booking | {"status": "confirmed"} if booking["status"] == "cancelled" else booking)
                    except Conflict:
                        pass  # copied by an earlier try
                    if booking["status"] == "cancelled":
                        store.update(booking)  # Google may not take a new event that is already cancelled
            gcal.keychain_save(data)
            remember(storage="google", calendar=calendar, google_ends=data.get("ends"))
    except gcal.CalendarHidden:
        raise SetupProblem("That Google account can't see the calendar your bookings are in, so nothing was changed.",
                           "Choose the account you used before: appointments connect google   Or start with an empty calendar: appointments connect google --new-calendar") from None
    except (Unavailable, Conflict) as problem:
        raise SetupProblem(str(problem), "Nothing was switched. Run: appointments connect google") from None


def step_storage(term, options):
    choice = options.get("storage")
    if choice == "file" and record().get("storage") == "google":
        raise SetupProblem("Bookings are already in Google Calendar.", "Keep using it, or remove Appointments and set it up again.")
    if choice == "file":
        remember(storage="file")
    elif record().get("storage") != "google" and (choice == "google" or not record().get("storage")):
        if not term.interactive and choice != "google":
            raise NeedsPerson("Choose where bookings are kept: run  appointments connect google  (the person downloads a key and signs in), or  appointments setup --storage file")
        if not connect_google(term):
            remember(storage="file")
            term.say("  Bookings stay on this Mac. Switch any time with: appointments connect google")
    return "Bookings are kept in Google Calendar" if record()["storage"] == "google" else "Bookings are kept on this Mac"


# --- agents

def render_agents():
    """Write both agent folders. CatalEx adds its own block to CLAUDE.md; onboarding puts it back."""
    target = files.home() / "agents"
    for role in ("owner", "customer"):
        folder = target / role
        (folder / ".claude").mkdir(parents=True, exist_ok=True, mode=0o700)
        shutil.copyfile(APP / "agents" / role / "CLAUDE.md", folder / "CLAUDE.md")
        shutil.copyfile(APP / "agents" / role / "settings.json", folder / ".claude/settings.json")
        environment = {"APPOINTMENTS_HOME": str(files.home())}
        files.write(folder / ".mcp.json", {"mcpServers": {"appointments": {"command": sys.executable, "args": [str(APP / "server.py"), "--role", role], "env": environment}}})
    return target


def step_agents(term, options):
    target, ids = render_agents(), {}
    for role, name, extra in (("owner", OWNER_NAME, ()), ("customer", CUSTOMER_NAME, ("--person-arg", "appointments=--person,--person-details"))):
        try:
            done = catalex.run("agents", "onboard", "--folder", str(target / role), "--name", name, "--agent", "claude", "--isolation", "folder", *extra, "--apply", timeout=240)
        except CatalexError as problem:
            raise SetupProblem(f"CatalEx couldn't add the {role} agent: {problem}", "Run: appointments setup") from None
        ids[role] = (done.get("agent") or {}).get("id")
        if not ids[role]:
            reasons = "; ".join(f["message"] for f in done.get("findings", []) if not f.get("repairable")) or "it gave no reason"
            raise SetupProblem(f"CatalEx didn't add the {role} agent: {reasons}", "Fix that, then run: appointments setup")
    remember(owner_agent=ids["owner"], customer_agent=ids["customer"])
    try:
        # Only the booking tool: no files, terminal or web for either agent.
        for agent in ids.values():
            catalex.run("agents", "tools", "--agent", agent, "--builtin-tool", "", "--terminal-access", "off")
        catalex.run("agents", "edit", ids["owner"], "--delegate-to", ids["customer"])
        catalex.run("agents", "edit", ids["customer"], "--delegate-to", "none", "--proactive-send", "on", "--web-view", "off")
        catalex.run("agents", "limits", "set", ids["customer"], "--proactive-hour", "60", "--proactive-day", "200")
    except CatalexError as problem:
        raise SetupProblem(f"CatalEx refused an agent setting: {problem}", "Run: appointments setup") from None
    return "Your two agents are ready"


# --- WhatsApp

def linked_numbers():
    """The account's linked WhatsApp numbers, with who answers what."""
    found = []
    for account in catalex.run("accounts", "list").get("accounts", []):
        if account.get("platform") != WHATSAPP:
            continue
        try:
            view = catalex.run("accounts", "entries", "show", account["id"])
        except CatalexError:
            continue
        if view.get("state") == "linked" and view.get("own_address"):
            own = "+" + view["own_address"].lstrip("+")
            found.append({"id": account["id"], "number": own, "agents": [
                {"id": a["agent"]["agent_id"], "name": a.get("agent_label", ""), "entries": a.get("entries") or []} for a in view.get("agents", [])]})
    return found


def _holder(link, entry):
    return next((a for a in link["agents"] if entry in a["entries"]), None)


def _choose_number(term, links, options):
    ours = [x for x in links if any(a["id"] == record().get("owner_agent") for a in x["agents"]) or x["id"] == record().get("account")]
    if ours or not links:
        return ours[0] if ours else None
    if not term.interactive and not options.get("use_linked"):
        raise NeedsPerson(f"This CatalEx account already has a linked WhatsApp number ending {links[0]['number'][-4:]}. Ask whether to use it, then run: appointments connect whatsapp --use-linked")
    for link in links:
        if options.get("use_linked") or term.yes(f"  WhatsApp number {link['number']} is already linked. Use it for Appointments?", True):
            return link
    return None


def _new_account(owner):
    whatsapp = lambda: [a["id"] for a in catalex.run("accounts", "list").get("accounts", []) if a.get("platform") == WHATSAPP]
    before = whatsapp()
    made = catalex.run("channels", "add", "--agent", owner, "--type", WHATSAPP, "--new", "--name", "Appointments")
    account = made.get("account_id") or (made.get("account") or {}).get("id") or next((a for a in whatsapp() if a not in before), None) or made.get("id")
    catalex.run("destinations", "setup", account, "--whatsapp_personal", "--action", "prepare", "--value", "risk_acknowledged=true", "--value", "agent_id=" + owner)
    return account


def _link(term, ids, options):
    """(the linked number or None, whether CatalEx dropped the link). Some CatalEx
    versions remove a link that isn't finished while the app's window is open, so
    a dropped one is started again with a new code."""
    known = lambda: [a["id"] for a in catalex.run("accounts", "list").get("accounts", [])]
    phone = ["--value", "phone=" + options["link_phone"]] if options.get("link_phone") else []
    for attempt in range(3):
        try:
            # A number that lost its link is linked again, with everyone it answers.
            account = record().get("account")
            if account not in known():
                account = _new_account(ids["owner_agent"])
                remember(account=account)
            catalex.interactive("destinations", "setup", account, "--whatsapp_personal", "--action", "link", *phone)
            link = next((x for x in linked_numbers() if any(a["id"] == ids["owner_agent"] for a in x["agents"])), None)
            if link or account in known():
                return link, False
        except CatalexError as problem:
            if problem.code != "NOT_FOUND":
                raise SetupProblem(f"CatalEx couldn't start the WhatsApp link: {problem}", "Run: appointments connect whatsapp") from None
        if attempt < 2:
            term.say("\n  CatalEx dropped that code. Scan the next one instead.\n")
    return None, True


def step_whatsapp(term, options):
    ids, links = record(), linked_numbers()
    link = _choose_number(term, links, options)
    if not link:
        notice = ("WhatsApp doesn't officially support linking agents like this, and it can restrict or ban numbers that do. "
                  "Use a number you can afford to lose, not your main business line.")
        if not options.get("accept_risk"):
            if not term.interactive:
                raise NeedsPerson(f"Tell the person: {notice} If they agree, ask them to run this themselves so they can scan the code: ! ~/.local/bin/appointments connect whatsapp --accept-risk")
            term.say(f"  {notice}")
            if not term.yes("  Link your WhatsApp number anyway?"):
                raise SetupProblem("WhatsApp isn't linked.", "When you're ready, run: appointments connect whatsapp")
        term.say("\n  On your phone: WhatsApp, Settings, Linked devices, Link a device. Then scan this code.\n")
        link, dropped = _link(term, ids, options)
        if dropped:
            raise SetupProblem("CatalEx keeps dropping the WhatsApp link.", "Close the CatalEx app's window, then run: appointments connect whatsapp")
        if not link:
            raise SetupProblem("WhatsApp isn't linked yet.", "Try again with: appointments connect whatsapp   No camera? Add --link-phone +YOURNUMBER for a code to type.")
    remember(account=link["id"], number=link["number"])
    _own_number(term, options | {"was_number": ids.get("number")}, link)
    return f"WhatsApp {link['number']} is linked"


def _own_number(term, options, link):
    """“Message yourself” must reach the owner agent, and nothing else may."""
    owner, own = record()["owner_agent"], link["number"]
    holder = _holder(link, own)
    try:
        if not any(a["id"] == owner for a in link["agents"]):
            if holder and not options.get("move_own"):
                question = f"“{holder['name']}” answers now when you message yourself. Give that chat to Appointments?"
                if not term.yes("  " + question, needs=f"{question} If yes, run: appointments connect whatsapp --use-linked --move-own"):
                    raise SetupProblem("Your own chat still belongs to another agent, so nothing changed.", "To change your mind, run: appointments connect whatsapp")
            catalex.run("channels", "add", "--agent", owner, "--type", WHATSAPP, "--account", link["id"])
        if holder and holder["id"] != owner:
            catalex.run("accounts", "entries", "move", link["id"], "--from", holder["id"], "--to", owner, own)
            remember(own_number_from=holder["id"])
        elif not holder:
            catalex.run("accounts", "entries", "add", link["id"], "--agent", owner, own)
        # Another number than before: the old one is a stranger's chat now.
        before = options.get("was_number")
        if before and before != own and (_holder(link, before) or {}).get("id") == owner:
            catalex.run("accounts", "entries", "remove", link["id"], "--agent", owner, before)
    except CatalexError as problem:
        raise SetupProblem(f"CatalEx couldn't connect your own chat: {problem}", "Run: appointments connect whatsapp") from None


def set_test_number(value):
    """The one number whose messages reach the customer agent. Entries the owner
    added later, such as +91*, are left alone."""
    ids, number = record(), settings.phone(value)
    if not ids.get("account"):
        raise Invalid("Link WhatsApp first: appointments connect whatsapp")
    if number == ids["number"]:
        raise Invalid("That's your own number. Use a different phone, so you can try it as a customer.")
    try:
        link = next((x for x in linked_numbers() if x["id"] == ids["account"]), None)
        if not link:
            raise Invalid("WhatsApp isn't linked any more: appointments connect whatsapp")
        customer, holder = ids["customer_agent"], _holder(link, number)
        if holder and holder["id"] != customer:
            raise Invalid(f"“{holder['name']}” already answers that number. Use another one.")
        before = ids.get("test_number")
        if not any(a["id"] == customer for a in link["agents"]):
            catalex.run("channels", "add", "--agent", customer, "--type", WHATSAPP, "--account", link["id"], "--entries", number)
        elif not holder:
            catalex.run("accounts", "entries", "add", link["id"], "--agent", customer, number)
        if before and before != number and _holder(link, before):
            catalex.run("accounts", "entries", "remove", link["id"], "--agent", customer, before)
        catalex.run("accounts", "limits", "set", link["id"], "--agent", customer, "--per-person-hour", "20", "--per-person-day", "60")
    except CatalexError as problem:
        raise Invalid(f"CatalEx couldn't add that number: {problem}") from None
    remember(test_number=number)
    return number


def step_test_number(term, options):
    saved = record().get("test_number")
    if saved and not options.get("test_number"):
        try:
            set_test_number(saved)  # also puts it back after WhatsApp was linked anew
        except Invalid as problem:
            raise SetupProblem(str(problem), "Run: appointments set test-number +NUMBER") from None
    else:
        given = options.get("test_number")
        while True:
            value = given or term.ask("  Which other phone number will you test with, as a customer? (Return to skip)", "" if term.interactive else None,
                                      needs="Ask for one other phone number to test with as a customer, then run: appointments set test-number +NUMBER")
            if not value:
                return "No test number yet. Add one with: appointments set test-number +NUMBER"
            try:
                set_test_number(value)
                break
            except Invalid as problem:
                if given:
                    raise SetupProblem(str(problem), "Run: appointments set test-number +NUMBER") from None
                term.say(f"  {problem}")
    return f"Only {record()['test_number']} can book for now"


def step_service(term, options):
    start(say=term.say)
    return "The website is running"


STEPS = [("Claude Code", step_claude), ("CatalEx", step_catalex), ("CatalEx sign-in", step_sign_in), ("Your business", step_business), ("Google Calendar", step_storage),
         ("Your agents", step_agents), ("WhatsApp", step_whatsapp), ("Test number", step_test_number), ("Start", step_service)]


def setup(term, options):
    term.say("\nAppointments, powered by CatalEx\n")
    for number, (title, step) in enumerate(STEPS, 1):
        term.say(f"[{number}/{len(STEPS)}] {title}")
        term.say(f"  ✓ {step(term, options)}")
    ids = record()
    term.say(f"""
Ready.

  You:            open WhatsApp, “Message yourself”, and ask “who's coming today?”""")
    if ids.get("test_number"):
        term.say(f"""  As a customer:  from {ids['test_number']}, message {ids['number']}: “can I book tomorrow?”

  Nobody else gets a reply. To let more people book, add their numbers for
  “{CUSTOMER_NAME}” in the CatalEx app, or in the CatalEx Manager group.""")
    term.say("  Website:        appointments open\n")


# --- running

def start(say=print):
    ids = record()
    if not catalex_ready(catalex_state()):
        try:
            catalex.run("start", timeout=240)
        except CatalexError as problem:
            say(f"  CatalEx didn't start: {problem}. Run: catalex doctor --fix")
    service.enable()
    _answers(ids, "everyone")


def stop():
    """Customers get no replies. CatalEx and other agents keep running."""
    ids = record()
    service.disable()
    _answers(ids, "owner")


def _answers(ids, who):
    try:
        link = next((x for x in linked_numbers() if x["id"] == ids.get("account")), None)
        if not link or not any(a["id"] == ids.get("customer_agent") for a in link["agents"]):
            return  # nobody reaches the customer agent yet
        catalex.run("accounts", "agents", "settings", "set", ids["account"], "--agent", ids["customer_agent"], "answers=" + who)
    except CatalexError as problem:
        raise SetupProblem(f"CatalEx couldn't turn customer replies {'on' if who == 'everyone' else 'off'}: {problem}", "Run: appointments status") from None


def status():
    """[(what, ok, detail, fix)]"""
    ids, checks = record(), []
    add = lambda *row: checks.append(dict(zip(("what", "ok", "detail", "fix"), row)))
    signed_in = claude_signed_in()
    add("Claude Code", signed_in, "signed in" if signed_in else "not signed in", "" if signed_in else "claude auth login")
    ready = bool(catalex.binary()) and catalex_ready(catalex_state())
    add("CatalEx", ready, "running" if ready else "not running or not signed in", "" if ready else "appointments setup")
    link, customer = None, None
    if ready and ids.get("account"):
        try:
            link = next((x for x in linked_numbers() if x["id"] == ids["account"]), None)
        except CatalexError:
            pass
    if link:
        customer = next((a for a in link["agents"] if a["id"] == ids.get("customer_agent")), None)
        owner_ok = (_holder(link, link["number"]) or {}).get("id") == ids.get("owner_agent")
        add("Your own chat", owner_ok, f"{link['number']} reaches your agent" if owner_ok else "another agent answers it", "" if owner_ok else "appointments connect whatsapp")
    add("WhatsApp", bool(link), "linked" if link else "not linked", "" if link else "appointments connect whatsapp")
    who = ", ".join(customer["entries"]) if customer and customer["entries"] else ""
    add("Who can book", bool(who), who or "nobody yet", "" if who else "appointments set test-number +NUMBER")
    if ids.get("storage") == "google":
        ok, detail = _google_works(ids)
        add("Bookings", ok, detail, "" if ok else "appointments connect google")
    else:
        add("Bookings", True, "kept on this Mac", "")
    running = service.running()
    add("Website and messages", running, "running" if running else "off, so customers aren't told about changes", "" if running else "appointments start")
    return checks


def _google_works(ids):
    from datetime import datetime, timedelta
    from .store import Unavailable
    try:
        now = datetime.now().astimezone()
        gcal.GoogleStore.connect().busy(now, now + timedelta(hours=1))
    except Unavailable as problem:
        return False, str(problem)
    ends = ids.get("google_ends")
    return True, "kept in Google Calendar" + (f"; Google asks you to sign in again on {time.strftime('%d %B', time.localtime(ends))}" if ends else "")


def uninstall(term, options):
    """Remove the agents and the program. Data goes only after its own yes."""
    if not options.get("yes") and not term.yes("Remove Appointments and its two agents? Customers will get no more replies.", needs="Confirm with --yes"):
        return False
    ids = record()
    service.disable()
    if ids.get("account") and ids.get("own_number_from"):
        try:
            catalex.run("accounts", "entries", "move", ids["account"], "--from", ids["owner_agent"], "--to", ids["own_number_from"], ids["number"])
            term.say("Your own chat went back to the agent that had it before.")
        except CatalexError as problem:
            term.say(f"Your own chat couldn't go back to its earlier agent: {problem}")
    problems = []
    for role in ("customer_agent", "owner_agent"):
        if ids.get(role):
            try:
                catalex.run("agents", "delete", ids[role], "--yes", timeout=180)
            except CatalexError as problem:
                if problem.code != "NOT_FOUND":
                    problems.append(str(problem))
    if problems:
        raise SetupProblem(f"CatalEx couldn't remove an agent: {problems[0]}", "Remove it in the CatalEx app, then run: appointments uninstall")
    delete = options.get("delete_data") or (term.interactive and term.yes("Also delete your settings, customers and bookings kept on this Mac?"))
    if delete:
        if ids.get("storage") == "google":
            gcal.disconnect()
            term.say("Your Google calendar “Appointments” stays in Google.")
        shutil.rmtree(files.home() / "data", ignore_errors=True)
    else:
        remember(owner_agent=None, customer_agent=None, account=None, number=None, test_number=None, own_number_from=None)
    for path in (files.home() / "agents", files.home() / "app", files.home() / "python", files.home() / "tools", files.home() / "python3"):
        path.unlink() if path.is_symlink() else shutil.rmtree(path, ignore_errors=True)
    link = Path(os.environ.get("APPOINTMENTS_BIN") or Path.home() / ".local/bin") / "appointments"
    if link.is_file():
        link.unlink()
    term.say("Appointments is removed." + ("" if delete else f" Your data is still in {files.home() / 'data'}."))
    return True
