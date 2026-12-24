"""Exact answers from a CSV or TSV file. The file is loaded into memory and never changed.

  python3 table.py FILE                  columns, types, blanks and a few rows
  python3 table.py FILE "SELECT ..."     one read-only SQL query; the table is called data

Several files: python3 table.py A.csv B.csv "SELECT ..." gives data, data2, ...
Numbers written like 1,234.50 or $12 are read as numbers.
"""
import csv
import re
import sqlite3
import sys
from pathlib import Path

ROWS = 200
NUMBER = re.compile(r"^[-+]?[$€£₹]?\s?[-+]?(\d{1,3}(,\d{2,3})+|\d+)?(\.\d+)?$")


def stop(message):
    print(message)
    sys.exit(1)


def value(text):
    text = text.strip()
    if not text:
        return None
    if NUMBER.match(text) and any(c.isdigit() for c in text):
        digits = re.sub(r"[$€£₹,\s]", "", text)
        if re.match(r"^[-+]?0\d", digits):  # an ID such as 00123
            return text
        return float(digits) if "." in digits else int(digits) if len(digits) < 18 else text
    return text


def load(con, table, path):
    try:
        text = Path(path).read_text(encoding="utf-8-sig", errors="replace")
    except OSError as problem:
        stop(f"Can't open {path}: {problem.strerror}.")
    if "\0" in text:
        stop("That isn't a CSV file. For Excel, export the sheet as CSV first.")
    try:
        dialect = csv.Sniffer().sniff(text[:20_000], ",;\t|")
    except csv.Error:
        dialect = csv.excel
    rows = [r for r in csv.reader(text.splitlines(keepends=True), dialect) if any(c.strip() for c in r)]
    if not rows:
        stop("The file is empty.")
    names, seen = [], set()
    for n, cell in enumerate(rows[0], 1):
        base = name = re.sub(r"\W+", "_", cell.strip().lower()).strip("_") or f"column_{n}"
        k = 2
        while name in seen:
            name, k = f"{base}_{k}", k + 1
        seen.add(name)
        names.append(name)
    con.execute(f"CREATE TABLE {table} ({', '.join(chr(34) + n + chr(34) for n in names)})")
    width, uneven = len(names), sum(len(r) != len(names) for r in rows[1:])
    con.executemany(f"INSERT INTO {table} VALUES ({', '.join('?' * width)})",
                    ([value(c) for c in (r + [""] * width)[:width]] for r in rows[1:]))
    return names, len(rows) - 1, uneven


def show(cursor):
    print(" | ".join(c[0] for c in cursor.description))
    rows = cursor.fetchmany(ROWS + 1)
    for r in rows[:ROWS]:
        print(" | ".join("" if v is None else str(v) for v in r))
    if len(rows) > ROWS:
        print(f"[Only the first {ROWS} rows are shown. Aggregate or add LIMIT.]")
    elif not rows:
        print("[No rows.]")


def describe(con, table, names, count, uneven):
    print(f"{table}: {count} rows")
    if uneven:
        print(f"Warning: {uneven} rows have a different number of cells than the header.")
    for n in names:
        blank, distinct, numbers, low, high = con.execute(
            f'SELECT sum("{n}" IS NULL), count(DISTINCT "{n}"), sum(typeof("{n}") IN (\'integer\',\'real\')), min("{n}"), max("{n}") FROM {table}').fetchone()
        filled = count - (blank or 0)
        kind = "number" if numbers and numbers == filled else "text" if not numbers else f"mixed: {numbers} numbers, {filled - numbers} text"
        print(f"- {n} ({kind}): {blank or 0} blank, {distinct} different, from {low} to {high}")
    show(con.execute(f"SELECT * FROM {table} LIMIT 5"))


def main(argv):
    if not argv or argv[0] in ("-h", "--help"):
        stop(__doc__)
    query = argv.pop() if len(argv) > 1 and re.match(r"\s*(select|with)\b", argv[-1], re.I) else None
    con = sqlite3.connect(":memory:")
    loaded = [(f"data{n if n > 1 else ''}", *load(con, f"data{n if n > 1 else ''}", path)) for n, path in enumerate(argv, 1)]
    if not query:
        for item in loaded:
            describe(con, *item)
        return
    allowed = {sqlite3.SQLITE_SELECT, sqlite3.SQLITE_READ, sqlite3.SQLITE_FUNCTION, sqlite3.SQLITE_RECURSIVE}
    con.set_authorizer(lambda action, *_: sqlite3.SQLITE_OK if action in allowed else sqlite3.SQLITE_DENY)
    steps = [0]

    def tick():
        steps[0] += 1
        return steps[0] > 3000  # about 300 million steps: a runaway query
    con.set_progress_handler(tick, 100_000)
    try:
        show(con.execute(query))
    except (sqlite3.Error, sqlite3.Warning) as problem:
        stop(f"That query didn't work: {problem}")


if __name__ == "__main__":
    main(sys.argv[1:])
