"""Questions about CSV files as tools. A file sent in one chat can't be opened from another."""
import contextlib
import io
from pathlib import Path

import table
from kit import mcp, people, store
from kit.mcp import Refused, tool

store.tables("CREATE TABLE IF NOT EXISTS sent(path TEXT PRIMARY KEY, ref TEXT NOT NULL);")


def opened(name):
    """The file, if this chat may see it: one the owner put in files/, or an attachment first opened here."""
    ref, file = people.here(), (store.HOME / name).resolve()
    shared, sent = (store.HOME / "files").resolve(), (store.HOME / ".relay/attachments").resolve()
    if file.is_file() and shared in file.parents:
        return str(file)
    if file.is_file() and sent in file.parents:
        with store.change() as db:
            db.execute("INSERT OR IGNORE INTO sent VALUES(?,?)", (str(file), ref))
            if db.execute("SELECT ref FROM sent WHERE path=?", (str(file),)).fetchone()["ref"] == ref:
                return str(file)
    raise Refused("I can't open that file in this chat. Ask them to send it here.")


def run(files, *query):
    if not files or len(files) > 5:
        raise Refused("Give one to five files.")
    said = io.StringIO()
    try:
        with contextlib.redirect_stdout(said):
            table.main([*map(opened, files), *query])
    except SystemExit:
        raise Refused(said.getvalue().strip()) from None
    return said.getvalue().strip()


@tool
def shared_files() -> list[str]:
    """The files the owner shares with everyone who can chat here."""
    people.here()
    folder = store.HOME / "files"
    return sorted(str(Path("files") / f.relative_to(folder)) for f in folder.rglob("*.csv")) if folder.exists() else []


@tool
def describe(files: list[str]) -> str:
    """Look at CSV files first: columns, types, blanks, ranges and five rows. Use the attachment's path, or one from shared_files. They become the tables data, data2, data3."""
    return run(files)


@tool
def query(files: list[str], sql: str) -> str:
    """Run one read-only SQLite query (SELECT or WITH) over the same files, as the tables data, data2, data3."""
    if not sql.strip().lower().startswith(("select", "with")):
        raise Refused("Only SELECT or WITH.")
    return run(files, sql.strip())


if __name__ == "__main__":
    mcp.serve("table")
