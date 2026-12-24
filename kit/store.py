"""One SQLite file per agent, in its data/ folder. Safe with several chats at once."""
import contextlib
import os
import sqlite3
from pathlib import Path

HOME = Path(os.environ.get("KIT_HOME") or Path(__file__).resolve().parent.parent)
TABLES = ["""
CREATE TABLE IF NOT EXISTS kit_settings(name TEXT PRIMARY KEY, value TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS kit_owner(ref TEXT PRIMARY KEY);
CREATE TABLE IF NOT EXISTS kit_tries(at REAL NOT NULL);
CREATE TABLE IF NOT EXISTS kit_tickets(ticket TEXT PRIMARY KEY, ref TEXT NOT NULL, expires REAL NOT NULL);
CREATE TABLE IF NOT EXISTS kit_jobs(
  id INTEGER PRIMARY KEY AUTOINCREMENT, ref TEXT NOT NULL, kind TEXT NOT NULL CHECK(kind IN ('text','ask')), body TEXT NOT NULL,
  next REAL NOT NULL, at TEXT, days TEXT, zone TEXT NOT NULL, created REAL NOT NULL);
CREATE TABLE IF NOT EXISTS kit_runs(
  job INTEGER NOT NULL, due REAL NOT NULL, state TEXT NOT NULL, text TEXT, note TEXT, tries INTEGER NOT NULL DEFAULT 0,
  updated REAL NOT NULL, PRIMARY KEY(job, due));
"""]


def tables(sql):
    """Add an app's own tables: CREATE ... IF NOT EXISTS statements."""
    TABLES.append(sql)


def connect():
    folder = HOME / "data"
    folder.mkdir(mode=0o700, parents=True, exist_ok=True)
    db = sqlite3.connect(folder / "agent.db", timeout=20, isolation_level=None)
    db.row_factory = sqlite3.Row
    db.execute("PRAGMA journal_mode=WAL")
    db.execute("PRAGMA foreign_keys=ON")
    for sql in TABLES:
        db.executescript(sql)
    return db


@contextlib.contextmanager
def change():
    """Everything inside happens, or nothing does."""
    db = connect()
    try:
        db.execute("BEGIN IMMEDIATE")
        yield db
        db.execute("COMMIT")
    except BaseException:
        if db.in_transaction:
            db.execute("ROLLBACK")
        raise
    finally:
        db.close()


def rows(sql, *values):
    with contextlib.closing(connect()) as db:
        return db.execute(sql, values).fetchall()


def one(sql, *values):
    found = rows(sql, *values)
    return found[0] if found else None


def setting(name, value=None):
    if value is None:
        row = one("SELECT value FROM kit_settings WHERE name=?", name)
        return row["value"] if row else None
    with change() as db:
        db.execute("INSERT INTO kit_settings VALUES(?,?) ON CONFLICT(name) DO UPDATE SET value=excluded.value", (name, str(value)))
    return value
