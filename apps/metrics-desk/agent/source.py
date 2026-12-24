"""The business's database: SQLite directly, PostgreSQL through psql. Read-only, always.

Run once on the Mac, in this folder:

  python3 source.py sqlite /path/to/shop.db
  python3 source.py postgres        asks for the address and login; kept in the Keychain
  python3 source.py status | forget
"""
import csv
import getpass
import io
import os
import re
import shutil
import sqlite3
import subprocess
import sys
import time
from pathlib import Path
from urllib.parse import quote

from kit import keys, store
from kit.mcp import Refused

import guard

SECONDS, ROWS, CELL = 15, 200, 300
NULL = "\u2400"  # how psql writes "no value"
PLACES = ("/opt/homebrew/bin/psql", "/opt/homebrew/opt/libpq/bin/psql", "/usr/local/bin/psql", "/usr/local/opt/libpq/bin/psql",
          "/Applications/Postgres.app/Contents/Versions/latest/bin/psql")


def kind():
    found = store.setting("database")
    if not found:
        raise Refused("No database is connected yet. On the Mac, in this agent's folder, run: python3 source.py sqlite FILE, or python3 source.py postgres")
    return found


def allowed():
    """{name in queries: (schema, real name, [columns the owner shows])}"""
    tables = {}
    for row in store.rows("SELECT * FROM desk_columns WHERE shown=1 ORDER BY tbl,position"):
        tables.setdefault(row["tbl"], (row["schema"], row["real"], []))[2].append(row["col"])
    return tables


def query(sql, most=ROWS):
    """(column names, rows, True if there was more, the query as it ran) for a query somebody wrote."""
    tables = allowed()
    if kind() == "sqlite":
        ready = guard.rewrite(sql, tables, ["main", "temp"])
        return (*sqlite(ready, tables, most), ready)
    ready = guard.rewrite(sql, tables, [r[0] for r in postgres("SELECT nspname FROM pg_catalog.pg_namespace", 10_000)[1]] + [keys.load("database")["dbname"]])
    return (*postgres(ready, most), ready)


def plain(problem):
    text = re.sub(r"\s+", " ", str(problem)).strip()[:300]
    hint = " It may be hidden, or spelled differently." if re.search(r"no such|does not exist|prohibited|not authorized", text) else ""
    return f"The database refused that: {text}.{hint}"


# --- SQLite

def sqlite(sql, tables=None, most=ROWS):
    """With `tables`, SQLite itself also refuses any other table, column or function."""
    path = store.setting("sqlite_path")
    if not Path(path).is_file():
        raise Refused("The database file isn't where it was. The owner needs to connect it again.")
    end, late = time.monotonic() + SECONDS, []

    def clock():
        late.extend([1] if time.monotonic() > end else [])
        return 1 if late else 0

    may = {(real.lower(), c.lower()) for _, real, columns in (tables or {}).values() for c in columns}
    names = {real.lower() for real, _ in may}

    def permit(action, one, two, _schema, view):
        if action == sqlite3.SQLITE_SELECT:
            return sqlite3.SQLITE_OK
        if action == sqlite3.SQLITE_FUNCTION:
            return sqlite3.SQLITE_OK if two.lower() in guard.FUNCTIONS | {"like", "current_date", "current_timestamp"} else sqlite3.SQLITE_DENY
        if action == sqlite3.SQLITE_READ:
            fine = (one.lower(), two.lower()) in may or (one.lower() in names and not two) or (view and view.lower() in names)
            return sqlite3.SQLITE_OK if fine else sqlite3.SQLITE_DENY
        return sqlite3.SQLITE_DENY

    db = None
    try:
        db = sqlite3.connect(f"file:{quote(path)}?mode=ro", uri=True, timeout=5)
        db.execute("PRAGMA query_only=ON")
        if tables is not None:
            db.set_authorizer(permit)
        db.set_progress_handler(clock, 5000)
        cursor = db.execute(sql)
        rows = cursor.fetchmany(most + 1)
        return [c[0] for c in cursor.description], [[short(v) for v in r] for r in rows[:most]], len(rows) > most
    except sqlite3.Error as problem:
        raise Refused(f"That took longer than {SECONDS} seconds, so I stopped it. Ask for a shorter period." if late else plain(problem)) from None
    finally:
        if db:
            db.close()


def short(value):
    if isinstance(value, bytes):
        return "(file)"
    return value[:CELL] + "..." if isinstance(value, str) and len(value) > CELL else value


# --- PostgreSQL

def psql():
    return shutil.which("psql") or next((p for p in PLACES if os.access(p, os.X_OK)), None)


def postgres(sql, most=ROWS, login=None):
    """The query runs as a cursor in a read-only transaction, so the server refuses anything that isn't a SELECT."""
    login, program = login or keys.load("database"), psql()
    if not login:
        raise Refused("The database login is missing. The owner needs to run: python3 source.py postgres")
    if not program:
        raise Refused("PostgreSQL's psql program isn't installed on this Mac.")
    script = f"""SET SESSION CHARACTERISTICS AS TRANSACTION READ ONLY;
BEGIN TRANSACTION READ ONLY;
SET LOCAL statement_timeout = {SECONDS * 1000};
SET LOCAL lock_timeout = 3000;
SET LOCAL search_path = '';
DECLARE desk_rows NO SCROLL CURSOR FOR {sql};
FETCH FORWARD {most + 1} FROM desk_rows;
ROLLBACK;
"""
    # The login goes through the environment, never the command line. The query goes through standard input.
    env = {"PATH": "/usr/bin:/bin", "HOME": os.environ.get("HOME", "/"), "PGCONNECT_TIMEOUT": "10", "PGAPPNAME": "Metrics Desk", "PGCLIENTENCODING": "UTF8",
           "PGPASSFILE": "/dev/null", **{f"PG{k.upper().replace('DBNAME', 'DATABASE')}": str(v) for k, v in login.items()}}
    try:
        done = subprocess.run([program, "-X", "-q", "-w", "--csv", "-v", "ON_ERROR_STOP=1", "-P", f"null={NULL}", "-f", "-"],
                              input=script, capture_output=True, text=True, timeout=SECONDS + 15, env=env)
    except subprocess.TimeoutExpired:
        raise Refused("The database didn't answer in time.") from None
    if done.returncode:
        if "statement timeout" in done.stderr:
            raise Refused(f"That took longer than {SECONDS} seconds, so the database stopped it. Ask for a shorter period.")
        error = re.search(r"(?:ERROR|FATAL):\s*(.+)", done.stderr)
        raise Refused(plain(error[1] if error else "it can't be reached with this login"))
    table = list(csv.reader(io.StringIO(done.stdout)))
    rows = [[None if v == NULL else short(v) for v in r] for r in table[1:]]
    return (table[0] if table else []), rows[:most], len(rows) > most


# --- What is in it, for the owner's choice. These queries are ours, not somebody's.

def look():
    """[(schema, table, column)] of everything in the database."""
    if kind() == "sqlite":
        found = sqlite("SELECT 'main', m.name, c.name FROM sqlite_master m JOIN pragma_table_info(m.name) c WHERE m.type IN ('table','view') "
                       "AND m.name NOT LIKE 'sqlite~_%' ESCAPE '~' ORDER BY m.name, c.cid", None, 5000)
    else:
        found = postgres("SELECT table_schema, table_name, column_name FROM information_schema.columns "
                         "WHERE table_schema NOT IN ('pg_catalog','information_schema') ORDER BY 1, 2, ordinal_position", 5000)
    return [tuple(r) for r in found[1]]


def sample(schema, table, columns):
    sql = f"SELECT {', '.join(map(guard.name, columns))} FROM {guard.name(schema)}.{guard.name(table)} LIMIT 200"
    return (sqlite(sql, None) if kind() == "sqlite" else postgres(sql))[1]


def main(argv):
    command = argv[0] if argv else ""
    if command == "sqlite" and len(argv) == 2:
        path = Path(argv[1]).expanduser().resolve()
        if not path.is_file():
            raise SystemExit(f"There is no file at {path}.")
        before = store.setting("sqlite_path")
        store.setting("sqlite_path", path)
        store.setting("database", "sqlite")
        try:
            count = len({r[1] for r in look()})
        except Refused as problem:
            raise SystemExit(str(problem)) from None
        changed(before != str(path))
        print(f"Connected. I can see {count} tables; none can be used until you allow them in the chat.")
    elif command == "postgres":
        if not psql():
            raise SystemExit("Install psql first, for example with: brew install libpq")
        print("Use a login that can only read. If you don't have one, ask whoever runs the database.")
        login = {"host": input("Address: ").strip(), "port": input("Port [5432]: ").strip() or "5432", "dbname": input("Database name: ").strip(),
                 "user": input("User: ").strip(), "password": getpass.getpass("Password (it stays hidden): "),
                 "sslmode": input("Encryption: verify-full, require or disable [require]: ").strip() or "require"}
        if login["sslmode"] not in ("verify-full", "require", "disable"):
            raise SystemExit("Choose verify-full, require or disable.")
        try:
            postgres("SELECT 1", login=login)
        except Refused as problem:
            raise SystemExit(str(problem)) from None
        before = keys.load("database") or {}
        keys.save("database", login)
        changed(store.setting("database") != "postgres" or any(before.get(k) != login[k] for k in ("host", "port", "dbname")))
        store.setting("database", "postgres")
        print("Connected. No table can be used until you allow it in the chat.")
    elif command == "status":
        print(f"connected to {store.setting('database')}" if store.setting("database") else "not connected")
    elif command == "forget":
        keys.forget("database")
        changed(True)
        with store.change() as db:
            db.execute("DELETE FROM kit_settings WHERE name IN ('database','sqlite_path')")
    else:
        raise SystemExit(__doc__)


def changed(other_database):
    """Permissions given for one database never carry over to another."""
    if other_database:
        with store.change() as db:
            db.execute("DELETE FROM desk_columns")


store.tables("""
CREATE TABLE IF NOT EXISTS desk_columns(tbl TEXT NOT NULL, schema TEXT NOT NULL, real TEXT NOT NULL, col TEXT NOT NULL, position INTEGER NOT NULL,
  shown INTEGER NOT NULL, why TEXT NOT NULL DEFAULT '', PRIMARY KEY(tbl, col));
""")

if __name__ == "__main__":
    main(sys.argv[1:])
