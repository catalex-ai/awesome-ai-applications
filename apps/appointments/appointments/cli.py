"""The appointments command."""
import argparse
import json
import subprocess
import sys

from . import __version__, install, service, settings
from .catalex import CatalexError
from .desk import Desk
from .settings import Invalid
from .store import Unavailable
from .terminal import NeedsPerson, Terminal
from .tools import Session

USAGE = """Appointments, powered by CatalEx

  appointments                      set up, or continue
  appointments status               what works, and how to fix what doesn't
  appointments open                 open the website

  appointments bookings [DAY]       the week ahead, or one day; --find NAME searches
  appointments book NAME WHEN       add one, such as: book "Asha Rao" "2027-01-05 10:00" --phone +15550100200
  appointments move ID WHEN         move one; without WHEN, to its next free time
  appointments cancel ID...         cancel
  appointments close FROM TO        close time; bookings in it move to their next free time
  appointments undo                 take back the last change

  appointments settings             every setting
  appointments set SETTING VALUE    change one, such as: set duration 45
  appointments connect google       keep bookings in Google Calendar
  appointments connect whatsapp     link WhatsApp again
  appointments start | stop         turn customer replies and the website on or off
  appointments uninstall            remove it
"""


def parser():
    top = argparse.ArgumentParser(prog="appointments", usage=USAGE, add_help=True)
    top.add_argument("--version", action="version", version=__version__)
    commands = top.add_subparsers(dest="command")
    setup = commands.add_parser("setup")
    for flag in ("--profile", "--name", "--days", "--hours", "--test-number", "--link-phone"):
        setup.add_argument(flag)
    setup.add_argument("--storage", choices=("google", "file"))
    connect = commands.add_parser("connect")
    connect.add_argument("what", choices=("google", "whatsapp"))
    connect.add_argument("--link-phone")
    connect.add_argument("--new-key", action="store_true", help="google: use another key file")
    connect.add_argument("--new-calendar", action="store_true", help="google: start with an empty calendar")
    for command in (setup, connect):
        for flag in ("--accept-risk", "--use-linked", "--move-own"):
            command.add_argument(flag, action="store_true")
    for name in ("status", "open", "start", "stop", "serve"):
        commands.add_parser(name).add_argument("--json", action="store_true")
    commands.add_parser("settings").add_argument("--json", action="store_true")
    bookings = commands.add_parser("bookings")
    bookings.add_argument("day", nargs="?")
    bookings.add_argument("--find", help="part of a name, phone, title or note")
    bookings.add_argument("--json", action="store_true")
    book = commands.add_parser("book")
    book.add_argument("name")
    book.add_argument("when")
    book.add_argument("--phone")
    book.add_argument("--title")
    book.add_argument("--minutes", type=int)
    move = commands.add_parser("move")
    move.add_argument("id")
    move.add_argument("when", nargs="?")
    commands.add_parser("cancel").add_argument("id", nargs="+")
    close = commands.add_parser("close")
    close.add_argument("start")
    close.add_argument("end")
    close.add_argument("--bookings", choices=("reschedule", "keep", "cancel"), default="reschedule")
    commands.add_parser("undo")
    for name in ("book", "move", "cancel", "close", "undo"):
        commands.choices[name].add_argument("--json", action="store_true")
    change = commands.add_parser("set")
    change.add_argument("setting", nargs="?")
    change.add_argument("value", nargs="*")
    change.add_argument("--file", help="a JSON file with several settings")
    change.add_argument("--yes", action="store_true")
    change.add_argument("--json", action="store_true")
    remove = commands.add_parser("uninstall")
    remove.add_argument("--yes", action="store_true")
    remove.add_argument("--delete-data", action="store_true")
    return top


def show_settings(as_json, term):
    values = settings.load()
    shown = {k: settings.show(k, values[k]) for k in settings.SPEC} | {"test-number": install.record().get("test_number", "")}
    if as_json:
        return term.say(json.dumps(shown, indent=1, ensure_ascii=False))
    group = None
    for key, (label, _, _, heading) in settings.SPEC.items():
        if heading != group:
            group = heading
            term.say(f"\n{heading}")
        term.say(f"  {key:<14} {shown[key].replace(chr(10), chr(10) + ' ' * 17) or '–'}")
    term.say(f"\nWho can book\n  {'test-number':<14} {shown['test-number'] or '–'}\n\nChange one with: appointments set duration 45")


def change(options, term):
    if options.file:
        try:
            with open(options.file, encoding="utf8") as handle:
                changes = json.load(handle)
        except (OSError, ValueError):
            raise Invalid("I couldn't read that file. It must be JSON.") from None
    else:
        key = options.setting or term.ask("Which setting?", needs="Name a setting. See: appointments settings")
        value = " ".join(options.value) if options.value else term.ask(f"New value for {key}", needs=f"Give a value: appointments set {key} VALUE")
        if key == "test-number":
            return term.say(f"Now {install.set_test_number(value)} can book.")
        changes = {key: value.replace("\\n", "\n")}
    desk = Desk()
    result = desk.change_settings(changes, ask_first=not options.yes)
    if not result["done"]:
        names = "\n".join(f"  {b['when']}  {b['name']}" for b in result["bookings_outside_hours"])
        if not term.interactive:
            raise NeedsPerson(f"These bookings would be outside the new hours. They stay unless moved:\n{names}\nNothing was saved. If that's fine, add --yes")
        term.say(f"These bookings would be outside the new hours. They stay where they are:\n{names}")
        if not term.yes("Save anyway?"):
            return term.say("Nothing changed.")
        result = desk.change_settings(changes)
    if options.json:
        return term.say(json.dumps(result, ensure_ascii=False))
    for key, value in result["settings"].items():
        term.say(f"{settings.SPEC[key][0]}: {value or '–'}")


def when(text):
    return text.strip().replace(" ", "T", 1)


def do(options, term):
    """A change to bookings, through the same tools as the owner's agent."""
    given = {k: v for k, v in vars(options).items() if v is not None}
    tool, arguments = {
        "book": lambda: ("create_booking", {"name": options.name, "start": when(options.when)} | {k: given[k] for k in ("phone", "title", "minutes") if k in given}),
        "move": lambda: ("move_bookings", {"moves": [{"booking_id": options.id, "start": when(options.when)}]}) if options.when else ("move_to_next_free", {"booking_ids": [options.id]}),
        "cancel": lambda: ("cancel_bookings", {"booking_ids": options.id}),
        "close": lambda: ("block_time", {"start": when(options.start), "end": when(options.end), "bookings": options.bookings}),
        "undo": lambda: ("undo_last_change", {}),
    }[options.command]()
    result = Session("owner", chat=False).call(tool, arguments)
    if options.json:
        term.say(json.dumps(result, ensure_ascii=False))
        return 0 if result["done"] else 1
    if not result["done"]:
        term.say(result.get("reason", "That didn't work."))
        for problem in result.get("problems", []) + result.get("failed", []):
            term.say(f"  {problem['name']}: {problem['reason']}")
        if result.get("free_times"):
            term.say("Free: " + ", ".join(t[11:16] for t in result["free_times"]))
    elif "blocked" in result:
        term.say("Closed.")
    elif "undid" in result:
        term.say(f"Undone: {result['undid']}")
    for b in result.get("bookings", []) + result.get("rescheduled", []) + result.get("cancelled", []):
        term.say(line(b))
    for b in result.get("bookings_still_in_it", []):
        term.say(f"Still in that time: {line(b).strip()}")
    for key, words in (("being_told", "Telling"), ("cannot_be_told", "Tell them yourself, they've never written to this number")):
        if result.get(key):
            term.say(f"{words}: {', '.join(result[key])}")
    if result.get("warning"):
        term.say(result["warning"])
    return 0 if result["done"] else 1


def line(b):
    # Titles come from other people: no control codes in the terminal.
    b = {k: "".join(c for c in v if c.isprintable()) if isinstance(v, str) else v for k, v in b.items()}
    if "when" not in b:
        return f"  {b['start'][:16].replace('T', ' ')} to {b['end'][:16].replace('T', ' ')}  {b['title'] or 'Closed'}  {b['booking_id']}"
    extra = "  ".join(x for x in (b.get("title"), b.get("phone"), "" if b["status"] == "confirmed" else b["status"]) if x)
    return f"  {b['when']}  {b['name']}  {extra + '  ' if extra else ''}{b['booking_id']}"


def main(words=None):
    options = parser().parse_args(words)
    term, command = Terminal(), options.command or "setup"
    given = vars(options)
    try:
        if command == "setup":
            install.setup(term, given)
        elif command == "connect":
            step = install.step_whatsapp if options.what == "whatsapp" else None
            if step:
                term.say(step(term, given))
            else:
                term.say("Bookings are kept in Google Calendar." if install.connect_google(term, new_key=options.new_key, new_calendar=options.new_calendar) else "Nothing changed.")
        elif command == "status":
            checks = install.status()
            if options.json:
                term.say(json.dumps(checks, ensure_ascii=False))
            else:
                for c in checks:
                    term.say(f"{'✓' if c['ok'] else '✗'} {c['what']}: {c['detail']}" + (f"\n    Fix: {c['fix']}" if c["fix"] else ""))
            return 0 if all(c["ok"] for c in checks) else 1
        elif command == "open":
            if not service.running():
                service.enable()
            seen = service.info()
            subprocess.run(["open", f"http://localhost:{seen['port']}/?key={seen['token']}"])
        elif command == "start":
            install.start(term.say)
            term.say("Appointments is on.")
        elif command == "stop":
            install.stop()
            term.say("Customers get no replies now. CatalEx and your other agents keep running.")
        elif command == "serve":
            service.serve()
        elif command == "settings":
            show_settings(options.json, term)
        elif command == "set":
            change(options, term)
        elif command == "bookings":
            found = Desk().bookings(options.day, query=options.find)
            if options.json:
                term.say(json.dumps(found, ensure_ascii=False))
            else:
                term.say("\n".join(line(b) for b in found["bookings"]) or "No bookings.")
        elif command in ("book", "move", "cancel", "close", "undo"):
            return do(options, term)
        elif command == "uninstall":
            install.uninstall(term, given)
    except CatalexError as problem:
        term.say(f"CatalEx: {problem}\nSee what's wrong with: appointments status")
        return 1
    except NeedsPerson as problem:
        term.say(f"\nWaiting for you: {problem}")
        return 3
    except install.SetupProblem as problem:
        term.say(f"\n{problem}\n{problem.fix}")
        return 1
    except (Invalid, Unavailable, RuntimeError) as problem:
        term.say(str(problem))
        return 1
    except KeyboardInterrupt:
        term.say("\nStopped. Run appointments setup to continue.")
        return 130
    return 0


if __name__ == "__main__":
    sys.exit(main())
