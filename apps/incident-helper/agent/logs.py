"""Log files and folders the owner allowed, read-only, with secrets taken out.

  python3 logs.py allow PATH     a log file, or a folder of them (.gz too)
  python3 logs.py list
  python3 logs.py remove PATH
"""
import gzip
import os
import re
import sys
import time
from datetime import datetime
from pathlib import Path

if __package__ in (None, ""):
    sys.path.insert(0, str(Path(__file__).resolve().parent))
import clean
import repo
from kit import clock, store
from kit.mcp import Refused

store.tables("CREATE TABLE IF NOT EXISTS log_places(label TEXT PRIMARY KEY, path TEXT NOT NULL UNIQUE);")
SECONDS, FILES, WIDTH = 25, 500, 600
BAD = re.compile(r"error|exception|fatal|critical|panic|traceback|fail|refused|timed? ?out|denied|killed|out of memory|unavailable|\s5\d\d(?:\s|$)", re.I)
ISO = re.compile(r"(\d{4}-\d\d-\d\d)[T ](\d\d:\d\d(?::\d\d)?)(?:[.,]\d+)?\s?(Z|[+-]\d\d:?\d\d)?")
WEB = re.compile(r"(\d\d)/([A-Z][a-z]{2})/(\d{4}):(\d\d:\d\d:\d\d) ([+-]\d{4})")
SYSLOG = re.compile(r"^([A-Z][a-z]{2}) +(\d{1,2}) (\d\d:\d\d:\d\d)")
MONTHS = "Jan Feb Mar Apr May Jun Jul Aug Sep Oct Nov Dec".split()


def files():
    """{name: path}, newest first. A link that leads out of an allowed folder isn't followed."""
    places = [(r["label"], Path(r["path"])) for r in store.rows("SELECT * FROM log_places ORDER BY label")]
    places.append(("attached", store.HOME / ".relay/attachments"))
    found = []
    for label, place in places:
        if place.is_file():
            found.append((label, place))
        for folder, inside, names in os.walk(place):
            inside[:] = [d for d in inside if not d.startswith(".")]
            for name in names:
                path = Path(folder, name)
                about = name[:-3] if name.endswith(".gz") else name
                if not name.startswith(".") and path.is_file() and not path.is_symlink() and not repo.skip(about):
                    found.append((f"{label}/{path.relative_to(place)}", path))
    found.sort(key=lambda f: -f[1].stat().st_mtime)
    return dict(found[:FILES])


def pick(name):
    known = files()
    if name and name not in known:
        raise Refused(f"There is no log called {name}. Use log_files for the names.")
    return {name: known[name]} if name else known


def moment(line, year, zone):
    """When a line was written, in seconds, or None. Times without a zone count as the owner's."""
    try:
        found = ISO.search(line[:120])
        if found:
            when = datetime.fromisoformat(f"{found[1]}T{found[2]}")
            offset = (found[3] or "").replace(":", "").replace("Z", "+0000")
        else:
            found = WEB.search(line[:200])
            if found:
                when, offset = datetime.fromisoformat(f"{found[3]}-{MONTHS.index(found[2]) + 1:02d}-{found[1]}T{found[4]}"), found[5]
            else:
                found = SYSLOG.search(line)
                if not found:
                    return None
                when, offset = datetime.fromisoformat(f"{year}-{MONTHS.index(found[1]) + 1:02d}-{int(found[2]):02d}T{found[3]}"), ""
        return when.replace(tzinfo=datetime.strptime(offset, "%z").tzinfo if offset else zone).timestamp()
    except ValueError:
        return None


def lines(path, until=None):
    """(number, seconds or None, raw line, hidden) for each line. A line without a time has the time of the one above."""
    zone, year, last, inside = clock.zone(clock.local_zone()), datetime.fromtimestamp(path.stat().st_mtime).year, None, 0
    with (gzip.open if path.name.endswith(".gz") else open)(path, "rb") as source:
        for number, raw in enumerate(source, 1):
            line = raw.decode("utf-8", "replace").rstrip("\r\n")
            hidden = inside > 0
            if "PRIVATE KEY-----" in line:
                hidden, inside = True, 0 if clean.CLOSE.search(line) else clean.LONGEST_KEY
            elif inside:
                inside -= 1
            last = moment(line, year, zone) or last
            yield number, last, line, hidden
            if until and time.time() > until:
                raise TimeoutError


def shown(line, hidden=False):
    return clean.GONE if hidden else clean.text(line[:20_000])[:WIDTH]


def scan(name, start, end):
    """Every line inside the window, over the chosen files, with a limit on time. Sends (name, number, seconds, line, hidden)."""
    until = time.time() + SECONDS
    for each, path in pick(name).items():
        if start and path.stat().st_mtime < start - 60:
            continue
        try:
            for number, at, line, hidden in lines(path, until):
                if not at or ((not start or at >= start) and (not end or at <= end)):
                    yield each, number, at, line, hidden
        except TimeoutError:
            yield each, 0, None, "I stopped here because reading took too long. Name one file and a shorter time.", False
            return
        except (OSError, EOFError):
            yield each, 0, None, "This file can't be read.", False


def search(text, name="", start=None, end=None, most=60):
    """Lines with the text. It is matched after secrets are gone, so a search can't be used to guess one."""
    wanted, found = text.lower(), []
    for each, number, _, line, hidden in scan(name, start, end):
        if not number:
            found.append(f"{each}: {line}")
        elif wanted in line.lower():
            safe = shown(line, hidden)
            if wanted in safe.lower():
                found.append(f"{each}:{number}: {safe}")
        if len(found) >= most:
            return found + ["There are more. Narrow the time or the text."]
    return found


def read(name, first, count):
    out = []
    if not name:
        raise Refused("Name the log file.")
    for number, _, line, hidden in lines(pick(name)[name]):
        if number >= first + count:
            break
        if number >= first:
            out.append(f"{number}: {shown(line, hidden)}")
    return out


def shape(line):
    """A line without what differs each time, so the same problem counts as one."""
    line = SYSLOG.sub("", WEB.sub("", ISO.sub("", line)))
    line = re.sub(r"\b[0-9a-f]{8}-[0-9a-f-]{27}\b|\b(?=[a-f]*\d)[0-9a-f]{7,}\b", "#", line, flags=re.I)
    return re.sub(r"\d+", "#", line).strip(" []-:")[:200]


def problems(name="", start=None, end=None):
    """Lines that look like trouble, counted by kind, with how often each came before the start."""
    kinds, notes = {}, []
    for each, number, at, line, hidden in scan(name, None, end):
        if not number:
            notes.append(f"{each}: {line}")
        elif not hidden and BAD.search(line):
            safe = shown(line)
            kind = kinds.setdefault((each, shape(safe)), {"before": 0, "count": 0})
            if start and at and at < start:
                kind["before"] += 1
                continue
            if not kind["count"]:
                kind.update(first=at, line=number, text=safe)
            kind.update(last=at)
            kind["count"] += 1
    told = [(each, k) for (each, _), k in kinds.items() if k["count"]]
    told.sort(key=lambda t: (t[1]["before"] > 0, -t[1]["count"]))
    span = lambda k: f"{repo.when(k['first'])} to {repo.when(k['last'])}" if k["first"] else "no times"  # noqa: E731
    news = lambda k: "" if not start or not k["first"] else f", {k['before']} before the start" if k["before"] else ", NEW: never before the start"  # noqa: E731
    return [f"{each}:{k['line']} {k['count']} times, {span(k)}{news(k)}\n  {k['text'][:300]}"
            for each, k in told[:20]] + ([f"and {len(told) - 20} more kinds"] if len(told) > 20 else []) + notes


def main(argv):
    command, place = argv[0] if argv else "", Path(argv[1]).expanduser().resolve() if len(argv) > 1 else None
    if command == "allow" and place:
        if not place.exists():
            raise SystemExit(f"There is nothing at {place}.")
        if place in (Path("/"), Path.home(), *Path.home().parents):
            raise SystemExit("That is too much. Choose the folder that holds the logs.")
        label, number = place.name, 2
        while store.one("SELECT 1 FROM log_places WHERE label=? AND path<>?", label, str(place)) or label == "attached":
            label, number = f"{place.name}-{number}", number + 1
        with store.change() as db:
            db.execute("INSERT OR IGNORE INTO log_places VALUES(?,?)", (label, str(place)))
        print(f"It may now read {place}.")
    elif command == "remove" and place:
        with store.change() as db:
            print("Removed." if db.execute("DELETE FROM log_places WHERE path=?", (str(place),)).rowcount else "That wasn't allowed anyway.")
    elif command == "list":
        print("\n".join(f"{r['label']}: {r['path']}" for r in store.rows("SELECT * FROM log_places ORDER BY label")) or "No logs are allowed yet.")
    else:
        raise SystemExit(__doc__)


if __name__ == "__main__":
    main(sys.argv[1:])
