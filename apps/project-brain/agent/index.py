"""What Project Brain knows: the searchable copy of the code, and its own notes."""
import contextlib

import repo
from kit import library, store

store.tables("""
CREATE TABLE IF NOT EXISTS passed(path TEXT PRIMARY KEY, blob TEXT NOT NULL);
CREATE TABLE IF NOT EXISTS notes(id INTEGER PRIMARY KEY, kind TEXT NOT NULL, text TEXT NOT NULL, checked TEXT NOT NULL, made REAL NOT NULL);
CREATE TABLE IF NOT EXISTS note_files(note INTEGER NOT NULL REFERENCES notes(id) ON DELETE CASCADE, path TEXT NOT NULL, blob TEXT NOT NULL, PRIMARY KEY(note, path));
""")


@contextlib.contextmanager
def ready(force=False):
    """The commit everything inside refers to. New commits are read first; no other chat moves it meanwhile."""
    warning = repo.refresh(force)
    with repo.alone("index"):
        sha = repo.head()
        if store.setting("indexed") != sha:
            catch_up(sha)
        yield sha, warning


def catch_up(sha):
    """Read only what differs. If it stops halfway, the next run finishes the rest."""
    now, others = repo.tree(sha)
    had = {d["source"]: d["link"] for d in library.sources(["code"])}
    passed = {r["path"]: r["blob"] for r in store.rows("SELECT * FROM passed")}
    for path in had:
        if path not in now:
            library.remove("code", path)
    unreadable = {p: b for p, b in passed.items() if now.get(p) == b}
    todo = {p: b for p, b in now.items() if had.get(p) != b and p not in unreadable}
    for path, text in repo.contents(todo):
        if text and text.strip():
            library.put("code", path, path, text, link=now[path])
        else:
            library.remove("code", path)
            unreadable[path] = now[path]
    counts = {}
    for why in [*others.values(), *["binary or empty"] * len(unreadable)]:
        counts[why] = counts.get(why, 0) + 1
    with store.change() as db:
        db.execute("DELETE FROM passed")
        db.executemany("INSERT INTO passed VALUES(?,?)", unreadable.items())
    store.setting("skipped", ", ".join(f"{n} {why}" for why, n in sorted(counts.items())) or "nothing")
    store.setting("last_read", f"{len(todo)} of {len(now)} files")
    store.setting("indexed", sha)


def drift(note, sha):
    """Which of a note's files are no longer what they were when it was last checked."""
    files = store.rows("SELECT * FROM note_files WHERE note=? ORDER BY path", note["id"])
    now = repo.tree(sha, *[f["path"] for f in files])[0]
    found = []
    for file in files:
        if now.get(file["path"]) != file["blob"]:
            last = repo.log(sha, "--", file["path"], most=1)
            found.append(f"{file['path']} {'changed' if file['path'] in now else 'is gone'}" + (f" in {last[0].sha[:9]} ({last[0].subject})" if last else ""))
    return [f["path"] for f in files], found


def describe(note, sha):
    files, moved = drift(note, sha)
    state = "OUT OF DATE, check before relying on it: " + "; ".join(moved) if moved else "still matches the code"
    return f"Note #{note['id']}, {note['kind']}, checked at {note['checked'][:9]} against {', '.join(files)}. {state}.\n{note['text']}"
