"""Searchable documents that can always say where an answer came from.

A shelf keeps sets apart: a chat's reference for private things, "shared" for what
everyone may see. Search reads only the shelves it is given.
"""
import hashlib
import re
import time

from . import store
from .mcp import Refused

store.tables("""
CREATE TABLE IF NOT EXISTS kit_docs(
  id INTEGER PRIMARY KEY, shelf TEXT NOT NULL, source TEXT NOT NULL, title TEXT NOT NULL, link TEXT, digest TEXT NOT NULL,
  dated TEXT, updated REAL NOT NULL, UNIQUE(shelf, source));
CREATE VIRTUAL TABLE IF NOT EXISTS kit_parts USING fts5(title, body, doc UNINDEXED, part UNINDEXED, line UNINDEXED, tokenize='porter unicode61');
""")
SIZE, MOST = 1400, 5_000_000
COMMON = set("a an and are as at be by can do does for from how i in is it its me my of on or our that the their there this to was we were what when where which who why will with you your".split())


def split(text):
    """(first line number, text) parts that break at blank lines where possible."""
    parts, start, held, size = [], 1, [], 0
    for number, line in enumerate(text.splitlines(), 1):
        for piece in [line[i:i + SIZE] for i in range(0, len(line), SIZE)] or [""]:
            if held and (size + len(piece) > SIZE or (not piece.strip() and size > SIZE * 0.6)):
                parts.append((start, "\n".join(held)))
                held, size, start = [], 0, number
            held.append(piece)
            size += len(piece) + 1
    parts.append((start, "\n".join(held)))
    return [(n, t) for n, t in parts if t.strip()]


def put(shelf, source, title, text, link="", dated=""):
    """Add or replace one document. Returns "added", "changed" or "same"."""
    if not text.strip():
        raise Refused(f"{title} has no text in it.")
    if len(text) > MOST:
        raise Refused(f"{title} is too long to keep.")
    digest = hashlib.sha256("\0".join((title, link, dated, text)).encode()).hexdigest()
    with store.change() as db:
        old = db.execute("SELECT id,digest FROM kit_docs WHERE shelf=? AND source=?", (shelf, source)).fetchone()
        if old and old["digest"] == digest:
            return "same"
        if old:
            db.execute("DELETE FROM kit_parts WHERE doc=?", (old["id"],))
            db.execute("UPDATE kit_docs SET title=?,link=?,digest=?,dated=?,updated=? WHERE id=?", (title, link, digest, dated, time.time(), old["id"]))
            doc = old["id"]
        else:
            doc = db.execute("INSERT INTO kit_docs(shelf,source,title,link,digest,dated,updated) VALUES(?,?,?,?,?,?,?)",
                             (shelf, source, title, link, digest, dated, time.time())).lastrowid
        db.executemany("INSERT INTO kit_parts(title,body,doc,part,line) VALUES(?,?,?,?,?)",
                       [(title, body, doc, n, line) for n, (line, body) in enumerate(split(text))])
    return "changed" if old else "added"


def remove(shelf, source):
    with store.change() as db:
        row = db.execute("SELECT id FROM kit_docs WHERE shelf=? AND source=?", (shelf, source)).fetchone()
        if row:
            db.execute("DELETE FROM kit_parts WHERE doc=?", (row["id"],))
            db.execute("DELETE FROM kit_docs WHERE id=?", (row["id"],))
    return bool(row)


def sources(shelves):
    marks = ",".join("?" * len(shelves))
    return store.rows(f"SELECT * FROM kit_docs WHERE shelf IN ({marks}) ORDER BY updated DESC", *shelves)


def search(shelves, question, limit=8):
    """The best parts: dicts with title, source, link, dated, line and text. Matches any word, best match first."""
    words = [w for w in dict.fromkeys(re.findall(r"\w+", question.lower())) if w not in COMMON][:24]
    if not words or not shelves:
        return []
    marks = ",".join("?" * len(shelves))
    match = " OR ".join(f'"{w}"' + ("*" if len(w) > 3 else "") for w in words)
    found = store.rows(f"""SELECT d.title,d.source,d.link,d.dated,d.updated,p.line,p.body AS text FROM kit_parts p JOIN kit_docs d ON d.id=p.doc
        WHERE kit_parts MATCH ? AND d.shelf IN ({marks}) ORDER BY bm25(kit_parts, 4.0, 1.0) LIMIT ?""", match, *shelves, limit)
    return [dict(r) for r in found]
