"""Metrics Desk's tools. The code decides who sees what; source.py and guard.py keep the database safe."""
import json
import re
import secrets
import time
import typing
from datetime import datetime
from decimal import Decimal, InvalidOperation

from kit import clock, mcp, people, store
from kit.mcp import Refused, tool

import guard
import ranges
import source

for name in ("remind", "schedule_work", "scheduled", "unschedule"):  # this app plans its own work
    mcp.TOOLS.pop(name, None)

store.tables("""
CREATE TABLE IF NOT EXISTS desk_readers(ref TEXT PRIMARY KEY, name TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS desk_invites(code TEXT PRIMARY KEY, name TEXT NOT NULL, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS desk_tries(at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS desk_metrics(
  id INTEGER PRIMARY KEY AUTOINCREMENT, name TEXT NOT NULL COLLATE NOCASE, means TEXT NOT NULL, value TEXT NOT NULL, tables_ TEXT NOT NULL, date_ TEXT NOT NULL,
  only_ TEXT NOT NULL, unit TEXT NOT NULL, splits TEXT NOT NULL, since TEXT NOT NULL, current INTEGER NOT NULL DEFAULT 1);
CREATE UNIQUE INDEX IF NOT EXISTS desk_one_meaning ON desk_metrics(name) WHERE current=1;
CREATE TABLE IF NOT EXISTS desk_answers(id INTEGER PRIMARY KEY AUTOINCREMENT, ref TEXT NOT NULL, at REAL NOT NULL, what TEXT NOT NULL, sql TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS desk_reports(id INTEGER PRIMARY KEY AUTOINCREMENT, ref TEXT NOT NULL, metrics TEXT NOT NULL, period TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS desk_alerts(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ref TEXT NOT NULL, metric TEXT NOT NULL COLLATE NOCASE, period TEXT NOT NULL, side TEXT NOT NULL, line TEXT NOT NULL, crossed INTEGER NOT NULL);
CREATE TABLE IF NOT EXISTS desk_planned(kind TEXT NOT NULL, number INTEGER NOT NULL, job INTEGER NOT NULL, words TEXT NOT NULL);
""")
PERSONAL = set("""email mail phone mobile tel telephone fax surname lastname firstname fullname username nickname address street postcode zip zipcode postal dob birth birthday
    birthdate age gender ssn passport licence license iban bic card account ip latitude longitude lat lng salary wage note notes comment comments message messages bio""".split())
SECRET = {"password", "passwd", "pwd", "token", "secret", "hash", "salt", "apikey", "pin", "cvv", "cvc"}
PEOPLE = re.compile(r"customer|client|user|person|people|contact|employee|staff|member|patient|student|lead|guest|subscriber|donor|driver|tenant|account", re.I)
LOOKS = [("email addresses", re.compile(r"[^@\s]+@[^@\s]+\.\w+")), ("phone numbers", re.compile(r"\+?\(?\d[\d\s().-]{8,18}\d"))]


def reader():
    """The owner, or a chat the owner let in."""
    if not people.is_owner() and not store.one("SELECT 1 FROM desk_readers WHERE ref=?", people.here()):
        raise Refused("This chat hasn't been let in yet. The owner can give you a code. If you are the owner, send me the owner code from setup.")
    return people.here()


def today():
    return datetime.now(clock.zone(clock.local_zone())).date()


# --- The owner chooses what may be read

def why_hidden(table, column, values):
    words = [w.lower() for w in re.findall(r"[A-Z]?[a-z]+|[A-Z]+|\d+", column)]
    if SECRET & set(words) or "".join(words) in SECRET:
        return "secret"
    if PERSONAL & set(words) or "".join(words) in PERSONAL or ("name" in words and (PEOPLE.search(table) or PEOPLE.search(column) or {"first", "last", "full"} & set(words))):
        return "personal, by its name"
    for what, look in LOOKS:
        if any(isinstance(v, str) and look.fullmatch(v.strip()) and not re.fullmatch(r"\d{4}-\d\d-\d\d.*", v.strip()) for v in values):
            return f"holds {what}"
    return ""


@tool
def look_at_database() -> str:
    """Owner only: every table and column in the database, and which ones are allowed so far."""
    people.need_owner()
    shown = {(r["schema"], r["real"], r["col"]): r["shown"] for r in store.rows("SELECT * FROM desk_columns")}
    tables = {}
    for schema, table, column in source.look():
        tables.setdefault((schema, table), []).append(column)
    lines = []
    for (schema, table), columns in tables.items():
        known = any((schema, table, c) in shown for c in columns)
        marks = [c + ("" if not known or shown.get((schema, table, c)) else " (hidden)") for c in columns]
        lines.append(f"{called(schema, table)}: {'allowed' if known else 'not allowed'}. {', '.join(marks)}")
    return "\n".join(lines) or "The database has no tables."


def called(schema, table):
    return table if schema in ("main", "public") else f"{schema}_{table}"


@tool
def allow_table(table: str) -> str:
    """Owner only: let questions use one table, named as in look_at_database. Personal and secret columns stay hidden; tell the owner which."""
    people.need_owner()
    columns = [(s, t, c) for s, t, c in source.look() if called(s, t).lower() == table.lower()]
    if not columns:
        raise Refused(f"There is no table called {table}.")
    schema, real, _ = columns[0]
    names = [c for s, t, c in columns if (s, t) == (schema, real)]
    values = source.sample(schema, real, names)
    marks = [(called(schema, real), schema, real, c, n, why_hidden(real, c, [r[n] for r in values])) for n, c in enumerate(names)]
    with store.change() as db:
        db.execute("DELETE FROM desk_columns WHERE tbl=?", (called(schema, real),))
        db.executemany("INSERT INTO desk_columns(tbl,schema,real,col,position,shown,why) VALUES(?,?,?,?,?,?,?)", [(*m[:5], int(not m[5]), m[5]) for m in marks])
    hidden = [f"{m[3]} ({m[5]})" for m in marks if m[5]]
    return f"{table} can be used. Shown: {', '.join(m[3] for m in marks if not m[5]) or 'nothing'}. Hidden: {', '.join(hidden) or 'nothing'}."


@tool
def block_table(table: str) -> str:
    """Owner only: stop questions from using a table."""
    people.need_owner()
    with store.change() as db:
        if not db.execute("DELETE FROM desk_columns WHERE lower(tbl)=lower(?)", (table,)).rowcount:
            raise Refused(f"{table} wasn't allowed.")
    return f"{table} can't be used any more. Metrics that need it will stop working."


@tool
def show_column(table: str, column: str, show: bool) -> str:
    """Owner only: show or hide one column. Show a personal column only when the owner names it and says yes after hearing that everyone who can ask will see it in answers."""
    people.need_owner()
    row = store.one("SELECT * FROM desk_columns WHERE lower(tbl)=lower(?) AND lower(col)=lower(?)", table, column)
    if not row:
        raise Refused(f"{table} has no column {column}, or the table isn't allowed yet.")
    if show and row["why"] == "secret":
        raise Refused("Passwords, tokens and the like are never shown.")
    with store.change() as db:
        db.execute("UPDATE desk_columns SET shown=? WHERE tbl=? AND col=?", (int(show), row["tbl"], row["col"]))
    return f"{row['tbl']}.{row['col']} is {'shown' if show else 'hidden'} now."


# --- Metrics

def metric(name):
    row = store.one("SELECT * FROM desk_metrics WHERE name=? AND current=1", name.strip())
    if not row:
        known = [r["name"] for r in store.rows("SELECT name FROM desk_metrics WHERE current=1 ORDER BY name")]
        raise Refused(f"There is no metric called {name}. Defined so far: {', '.join(known) or 'none'}.")
    return row


def build(m, first=None, end=None, select="", group=""):
    where = [f"({m['only_']})"] if m["only_"] else []
    if m["date_"] and first:
        where += [f"({m['date_']}) >= '{first}'", f"({m['date_']}) < '{end}'"]
    return (f"SELECT {select + ', ' if select else ''}{m['value']} AS value FROM {m['tables_']}" + (f" WHERE {' AND '.join(where)}" if where else "")
            + (f" GROUP BY 1 {group}" if group else ""))


def number(value):
    try:
        return None if value is None else Decimal(str(value))
    except InvalidOperation:
        raise Refused(f"That metric gives {str(value)[:40]!r}, which isn't a number.") from None


def show(value, unit=""):
    if value is None:
        return "no data"
    value = number(value)
    text = f"{int(value):,}" if value == value.to_integral_value() else f"{value:,.2f}" if abs(value) >= 1 else f"{value:.4f}".rstrip("0")
    return f"{text} {unit}".strip()


def ask(m, first, end):
    _, rows, _, ran = source.query(build(m, first, end))
    if len(rows) != 1:
        raise Refused("That metric gives several rows instead of one number.")
    return number(rows[0][-1]), ran


@tool
def define_metric(name: str, means: str, value: str, tables: str, date_column: str = "", only: str = "", unit: str = "", splits: dict = {}) -> str:
    """Owner only: save what a number means, or change it. It is run as SELECT value FROM tables WHERE only AND date_column in the period.
    means: the owner's words, in one plain sentence. value: such as count(DISTINCT customer_id). tables: such as orders o JOIN customers c ON c.id = o.customer_id.
    only: such as o.status = 'paid'. date_column: the date the period applies to; empty for a number that has no period, such as stock today.
    splits: what it may be broken down by, such as {"region": "c.region"}. Read back the meaning and the test value and ask if both are right."""
    people.need_owner()
    if not re.fullmatch(r"[\w][\w %&/()-]{1,59}", name.strip()) or not means.strip():
        raise Refused("Give the metric a short name and a sentence that says what it means.")
    parts = {"value": value, "tables": tables, "date_column": date_column, "only": only, **{str(k): v for k, v in splits.items()}}
    for part, text in parts.items():
        if not isinstance(text, str) or not (text.strip() or part in ("date_column", "only")):
            raise Refused(f"{part} should be a piece of SQL.")
        guard.tokens(text)  # each piece whole on its own, so none can change what the others mean
    m = {"name": name.strip(), "means": means.strip(), "value": value, "tables_": tables, "date_": date_column.strip(), "only_": only.strip(), "unit": unit.strip()}
    first, end = ranges.between("last 30 days", today())
    if m["date_"]:
        dates = source.query(f"SELECT min({m['date_']}) AS a, max({m['date_']}) AS b FROM {tables}")[1][0]
        if any(d is not None and not re.match(r"\d{4}-\d\d-\d\d", str(d)) for d in dates):
            raise Refused(f"The dates look like {str(dates[1])[:30]}, not like 2026-01-31. Turn them into dates in date_column, for example datetime(created, 'unixepoch').")
    result, ran = ask(m, first, end)
    for label, text in splits.items():
        source.query(build(m, first, end, text, "ORDER BY 2 DESC"), 50)
    with store.change() as db:
        old = db.execute("UPDATE desk_metrics SET current=0 WHERE name=? AND current=1", (m["name"],)).rowcount
        db.execute("INSERT INTO desk_metrics(name,means,value,tables_,date_,only_,unit,splits,since) VALUES(?,?,?,?,?,?,?,?,?)",
                   (*m.values(), json.dumps(splits), str(today())))
    when = ranges.words(first, end) if m["date_"] else "right now"
    spread = f" The dates in the database run from {str(dates[0])[:10]} to {str(dates[1])[:10]}." if m["date_"] else ""
    return f"{'Changed' if old else 'Saved'}: {m['name']} means {m['means']}\nTest, {when}: {show(result, m['unit'])}.{spread}\nQuery: {ran}"


@tool
def remove_metric(name: str) -> str:
    """Owner only: remove a metric, with every report line and alert that uses it."""
    people.need_owner()
    m = metric(name)
    with store.change() as db:
        db.execute("UPDATE desk_metrics SET current=0 WHERE id=?", (m["id"],))
        for a in db.execute("SELECT id FROM desk_alerts WHERE metric=?", (m["name"],)).fetchall():
            unplan(db, "alert", a["id"])
        for r in db.execute("SELECT * FROM desk_reports").fetchall():
            left = [x for x in json.loads(r["metrics"]) if x.lower() != m["name"].lower()]
            if left:
                db.execute("UPDATE desk_reports SET metrics=? WHERE id=?", (json.dumps(left), r["id"]))
            else:
                unplan(db, "report", r["id"])
    return f"{m['name']} is gone, and so are its alerts."


@tool
def metrics() -> str:
    """The numbers this desk knows, what each means and what it can be split by. Call it before answering a question about a number."""
    reader()
    lines = []
    for m in store.rows("SELECT * FROM desk_metrics WHERE current=1 ORDER BY name"):
        splits = ", ".join(json.loads(m["splits"]))
        lines.append(f"{m['name']}: {m['means']} Unit: {m['unit'] or 'none'}. Defined {m['since']}."
                     + (f" Split by: {splits}." if splits else "") + ("" if m["date_"] else " No period: always the number right now."))
    return "\n".join(lines) or "Nothing is defined yet. The owner decides what each number means."


def remember(what, sql):
    with store.change() as db:
        db.execute("DELETE FROM desk_answers WHERE at<?", (time.time() - 90 * 86400,))
        return db.execute("INSERT INTO desk_answers(ref,at,what,sql) VALUES(?,?,?,?)", (people.here(), time.time(), what, sql)).lastrowid


def period_of(m, period):
    if not m["date_"]:
        return None, None, "right now"
    first, end = ranges.between(period, today())
    return first, end, ranges.words(first, end) + (", so far" if end > today() else "")


def measured(m, period, compare):
    first, end, when = period_of(m, period)
    value, ran = ask(m, first, end)
    text = f"{m['name']}: {show(value, m['unit'])} ({when})"
    if compare and first:
        a, b = ranges.before(period, today())
        old, _ = ask(m, a, b)
        change = f", {'up' if value > old else 'down'} {abs((value - old) / old * 100):.1f}%" if value is not None and old and value != old else ", no change" if value == old else ""
        text += f"\nBefore, {ranges.words(a, b)}: {show(old, m['unit'])}{change}"
    return value, text, ran


@tool
def measure(name: str, period: str = "last 30 days", split: str = "", every: str = "", compare: bool = False) -> str:
    """Work out one metric. period: today, yesterday, last 7 days, this/last week, month, quarter or year, or 2026-01-01 to 2026-01-31 (both days included).
    split: one of the metric's own. every: day, week or month, to see it over time. compare: also the period before.
    Always tell the person the number, the dates it covers and what the metric means."""
    reader()
    m = metric(name)
    if not split and not every:
        _, text, ran = measured(m, period, compare)
    else:
        first, end, when = period_of(m, period)
        if split and every:
            raise Refused("Choose either split or every.")
        if split:
            splits = {k.lower(): v for k, v in json.loads(m["splits"]).items()}
            if split.lower() not in splits:
                raise Refused(f"{m['name']} can't be split by {split}. It can by: {', '.join(splits) or 'nothing yet; the owner can add that'}.")
            sql = build(m, first, end, splits[split.lower()], "ORDER BY 2 DESC")
        else:
            forms = {"day": ("%Y-%m-%d", "YYYY-MM-DD"), "week": ("%Y week %W", 'IYYY "week" IW'), "month": ("%Y-%m", "YYYY-MM")}
            if every not in forms or not m["date_"]:
                raise Refused("Use every with day, week or month, for a metric that has a period.")
            lite, post = forms[every]
            sql = build(m, first, end, f"strftime('{lite}', {m['date_']})" if source.kind() == "sqlite" else f"to_char({m['date_']}, '{post}')", "ORDER BY 1")
        _, rows, more, ran = source.query(sql, 60)
        text = f"{m['name']} by {split or every} ({when})\n" + "\n".join(f"- {'(blank)' if r[0] is None else r[0]}: {show(r[1], m['unit'])}" for r in rows)
        text += "\nThere are more; these are the first 60." if more else "" if rows else "No data in this period."
        if split:
            text += "\nParts can add up to more than the total when the same thing counts in two of them."
    return f"{text}\nMeans: {m['means']}\nAnswer {remember(f'{name}, {when_text(m, period)}. Means: ' + m['means'], ran)}. show_query gives its query."


def when_text(m, period):
    return period_of(m, period)[2]


@tool
def query(sql: str, question: str) -> str:
    """Owner only: a question no metric covers. One SELECT with the allowed tables and columns, names without a schema; look_at_database lists them.
    If the owner defined a metric for the number, use measure instead. Say in plain words what you counted and which dates, and that it isn't a saved metric."""
    people.need_owner()
    columns, rows, more, ran = source.query(sql)
    lines = [" | ".join(map(str, columns))] + [" | ".join("" if v is None else str(v) for v in r) for r in rows]
    note = f"\nOnly the first {source.ROWS} rows." if more else "\nNo rows." if not rows else ""
    return "\n".join(lines) + note + f"\nAnswer {remember(question, ran)}. show_query gives its query."


@tool
def show_query(answer: int = 0) -> str:
    """The exact query behind an answer given in this chat, by its number, or behind the last one."""
    ref = reader()
    row = store.one("SELECT * FROM desk_answers WHERE ref=? AND (id=? OR ?=0) ORDER BY id DESC", ref, answer, answer)
    if not row:
        raise Refused("There is no such answer in this chat.")
    return f"{row['what']}\nRun {datetime.fromtimestamp(row['at']):%Y-%m-%d %H:%M}:\n{row['sql']}"


# --- Reports and alerts

def plan(db_kind, number_, body, at, days):
    line = clock.add("ask", body, at=at, days=days)
    with store.change() as db:
        db.execute("INSERT INTO desk_planned VALUES(?,?,?,?)", (db_kind, number_, int(re.match(r"#(\d+)", line)[1]), f"{at} {days}"))


def unplan(db, what, number_):
    for row in db.execute("SELECT job FROM desk_planned WHERE kind=? AND number=?", (what, number_)).fetchall():
        db.execute("DELETE FROM kit_jobs WHERE id=?", (row["job"],))
    db.execute("DELETE FROM desk_planned WHERE kind=? AND number=?", (what, number_))
    db.execute(f"DELETE FROM desk_{what}s WHERE id=?", (number_,))


def drop(what, number_):
    with store.change() as db:
        unplan(db, what, number_)


@tool
def schedule_report(metric_names: list[str], period: str, at: str, days: str = "daily") -> str:
    """Send this chat the listed metrics at a time (24-hour, such as 09:00) on days such as mon-fri, mon or daily. period as in measure; "yesterday" or "last week" suit reports. Confirm the time it returns."""
    ref = reader()
    if not 1 <= len(metric_names) <= 10:
        raise Refused("A report has 1 to 10 metrics.")
    names = [metric(n)["name"] for n in metric_names]
    ranges.between(period, today())
    with store.change() as db:
        report = db.execute("INSERT INTO desk_reports(ref,metrics,period) VALUES(?,?,?)", (ref, json.dumps(names), period)).lastrowid
    try:
        plan("report", report, f"Call run_report with number {report}. Answer with exactly the text it returns, nothing added or left out. If it fails, answer with its reason.", at, days)
    except Refused:
        drop("report", report)
        raise
    return f"Report {report}: {', '.join(names)}, {period}, at {at} {days} ({clock.local_zone()})."


@tool
def run_report(number: int) -> str:
    """The text of a report of this chat, right now."""
    ref = reader()
    row = store.one("SELECT * FROM desk_reports WHERE id=? AND ref=?", number, ref)
    if not row:
        raise Refused("There is no such report in this chat.")
    parts = []
    for name in json.loads(row["metrics"]):
        try:
            m = metric(name)
            parts.append(measured(m, row["period"], True)[1] + f"\nMeans: {m['means']}")
        except Refused as problem:
            parts.append(f"{name}: {problem}")
    return f"Your report for {today():%a} {today().day} {today():%b}\n\n" + "\n\n".join(parts)


@tool
def set_alert(name: str, side: typing.Literal["above", "below"], line: float, period: str = "today", times: str = "09:00,13:00,17:00", days: str = "daily") -> str:
    """Tell this chat when a metric goes above or below a line. It is checked at the given times, not all the time, so say so. It speaks once per crossing, and again only after the number came back."""
    ref = reader()
    m = metric(name)
    hours = [t.strip() for t in times.split(",") if t.strip()]
    if not 1 <= len(hours) <= 12:
        raise Refused("Give 1 to 12 times to check, such as 09:00,17:00.")
    value, text, _ = measured(m, period, False)
    over = past(value, side, Decimal(str(line)))
    with store.change() as db:
        alert = db.execute("INSERT INTO desk_alerts(ref,metric,period,side,line,crossed) VALUES(?,?,?,?,?,?)", (ref, m["name"], period, side, str(line), int(over))).lastrowid
    try:
        for hour in dict.fromkeys(hours):
            plan("alert", alert, f"Call check_alert with number {alert}. If it works, answer exactly {clock.QUIET}: the tool sends the message itself. If it fails, answer with its reason.", hour, days)
    except Refused:
        drop("alert", alert)
        raise
    return f"Alert {alert}: when {m['name']} ({period}) goes {side} {show(line)}, checked at {', '.join(hours)} {days} ({clock.local_zone()}).\nNow: {text}" + (
        f"\nIt is already {side} that, so you'll hear when it crosses again." if over else "")


def past(value, side, line):
    return value is not None and (value > line if side == "above" else value < line)


@tool
def check_alert(number: int) -> str:
    """Check one alert of this chat now. If the number just crossed the line, the message is sent by itself."""
    ref = reader()
    a = store.one("SELECT * FROM desk_alerts WHERE id=? AND ref=?", number, ref)
    if not a:
        raise Refused("There is no such alert in this chat.")
    m = metric(a["metric"])
    value, text, _ = measured(m, a["period"], False)
    over = past(value, a["side"], Decimal(a["line"]))
    with store.change() as db:
        # Whoever changes the mark sends the message, so two checks at once send one. Both happen or neither.
        first = db.execute("UPDATE desk_alerts SET crossed=? WHERE id=? AND crossed<>?", (int(over), number, int(over))).rowcount
        if first and over:
            words = f"{m['name']} went {a['side']} {show(a['line'])}.\n{text}\nMeans: {m['means']}"
            db.execute("INSERT INTO kit_jobs(ref,kind,body,next,zone,created) VALUES(?,'text',?,?,?,?)", (ref, words, time.time(), clock.local_zone(), time.time()))
    return f"{text}\n" + ("It just crossed, and the message is on its way." if first and over else "Still past the line; said before." if over else "Not past the line.")


@tool
def planned() -> str:
    """This chat's reports and alerts, with their numbers, and messages that didn't arrive."""
    ref = reader()
    times = {}
    for p in store.rows("SELECT * FROM desk_planned"):
        times.setdefault((p["kind"], p["number"]), []).append(p["words"])
    lines = [f"Report {r['id']}: {', '.join(json.loads(r['metrics']))}, {r['period']}, at {'; '.join(times.get(('report', r['id']), []))}" for r in store.rows("SELECT * FROM desk_reports WHERE ref=?", ref)]
    lines += [f"Alert {a['id']}: {a['metric']} ({a['period']}) {a['side']} {show(a['line'])}, checked at {'; '.join(times.get(('alert', a['id']), []))}" for a in store.rows("SELECT * FROM desk_alerts WHERE ref=?", ref)]
    bad = store.rows("SELECT r.due,r.note FROM kit_runs r JOIN kit_jobs j ON j.id=r.job WHERE j.ref=? AND r.state IN ('failed','missed') ORDER BY r.due DESC LIMIT 5", ref)
    return "\n".join(lines or ["No reports or alerts."]) + "".join(f"\nDidn't arrive, {datetime.fromtimestamp(b['due']):%Y-%m-%d %H:%M}: {b['note']}" for b in bad)


@tool
def stop(kind: typing.Literal["report", "alert"], number: int) -> str:
    """Stop a report or an alert of this chat."""
    ref = reader()
    if not store.one(f"SELECT 1 FROM desk_{kind}s WHERE id=? AND ref=?", number, ref):
        raise Refused(f"There is no {kind} {number} in this chat.")
    drop(kind, number)
    return f"Stopped {kind} {number}."


# --- Who else may ask

@tool
def let_in(name: str) -> str:
    """Owner only: a one-time code for one more person. They send it from their own chat and can then see the metrics, never write queries. In a group, everybody there gets in; say so."""
    people.need_owner()
    if not name.strip() or store.one("SELECT 1 FROM desk_readers WHERE lower(name)=lower(?)", name.strip()):
        raise Refused("Give a name that isn't on the list yet.")
    code = "-".join("".join(secrets.choice("ABCDEFGHJKMNPQRSTUVWXYZ23456789") for _ in range(4)) for _ in range(2))
    with store.change() as db:
        db.execute("DELETE FROM desk_invites WHERE lower(name)=lower(?) OR expires<?", (name.strip(), time.time()))
        db.execute("INSERT INTO desk_invites VALUES(?,?,?)", (code, name.strip()[:60], time.time() + 7 * 86400))
    return f"Code for {name.strip()}: {code}. It works once, within 7 days."


@tool
def use_code(code: str) -> str:
    """When someone sends a code they got from the owner, such as ABCD-2345."""
    ref, now = people.here(), time.time()
    with store.change() as db:
        db.execute("DELETE FROM desk_tries WHERE at<?", (now - 3600,))
        tries = db.execute("SELECT count(*) FROM desk_tries").fetchone()[0]
        found = db.execute("SELECT * FROM desk_invites WHERE code=? AND expires>?", (code.strip().upper(), now)).fetchone() if tries < 20 else None
        if found:
            db.execute("INSERT OR REPLACE INTO desk_readers VALUES(?,?)", (ref, found["name"]))
            db.execute("DELETE FROM desk_invites WHERE code=?", (found["code"],))
        else:
            db.execute("INSERT INTO desk_tries VALUES(?)", (now,))
    if not found:
        raise Refused("Too many wrong codes. Try again in an hour." if tries >= 20 else "That code isn't valid.")
    return f"Welcome, {found['name']}. Ask for any of the metrics."


@tool
def readers(remove: str = "") -> str:
    """Owner only: who was let in. With remove, take that person out and stop their reports and alerts."""
    people.need_owner()
    if remove:
        rows = store.rows("SELECT ref FROM desk_readers WHERE lower(name)=lower(?)", remove.strip())
        if not rows:
            raise Refused(f"{remove} isn't on the list.")
        for row in rows:
            for kind in ("report", "alert"):
                for item in store.rows(f"SELECT id FROM desk_{kind}s WHERE ref=?", row["ref"]):
                    drop(kind, item["id"])
            with store.change() as db:
                db.execute("DELETE FROM desk_readers WHERE ref=?", (row["ref"],))
    return "Let in: " + (", ".join(r["name"] for r in store.rows("SELECT name FROM desk_readers ORDER BY name")) or "nobody but you") + "."


if __name__ == "__main__":
    mcp.serve("metrics-desk")
