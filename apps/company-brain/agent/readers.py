"""The text of a document, using Python and what every Mac has."""
import csv
import io
import subprocess

from kit.mcp import Refused

PLAIN = {".md", ".markdown", ".txt", ".text", ".rst"}
TABLES = {".csv": ",", ".tsv": "\t"}
RICH = {".docx", ".doc", ".rtf", ".odt", ".html", ".htm"}
KINDS = PLAIN | set(TABLES) | RICH | {".pdf"}
BIGGEST = 30_000_000
PDF = """ObjC.import('PDFKit');
function run(paths) {
  const doc = $.PDFDocument.alloc.initWithURL($.NSURL.fileURLWithPath(paths[0]));
  if (doc.isNil()) return '';
  const pages = [];
  for (let n = 0; n < doc.pageCount; n++) {
    const text = ObjC.unwrap(doc.pageAtIndex(n).string) || '';
    if (text.trim()) pages.push('[page ' + (n + 1) + ']\\n' + text);
  }
  return pages.join('\\n\\n');
}"""


def decode(data):
    if data[:2] in (b"\xff\xfe", b"\xfe\xff"):
        return data.decode("utf-16", "replace")
    if b"\0" in data:
        raise Refused("it isn't a text file")
    try:
        return data.decode("utf-8-sig")
    except UnicodeDecodeError:
        return data.decode("cp1252", "replace")


def table(text, comma):
    """One line per row, each value with its column's name, so a row makes sense on its own."""
    csv.field_size_limit(BIGGEST)
    try:
        rows = [[" ".join(v.split()) for v in row] for row in csv.reader(io.StringIO(text), delimiter=comma)]
    except csv.Error:
        raise Refused("the table is damaged") from None
    if len(rows) < 2:
        return "\n".join(" ".join(r) for r in rows)
    head = rows[0]
    return "\n".join([" | ".join(head), *("; ".join(f"{head[n]}: {v}" if n < len(head) and head[n] else v for n, v in enumerate(r) if v) for r in rows[1:])])


def convert(*command):
    try:
        done = subprocess.run(command, capture_output=True, timeout=60)
    except (OSError, subprocess.TimeoutExpired):
        raise Refused("it couldn't be opened") from None
    if done.returncode:
        raise Refused("it couldn't be opened")
    return done.stdout.decode("utf-8", "replace").replace("\u2028", "\n").replace("\f", "\n")


def read(path):
    """The document's text. Refused says why there is none; OSError means try again later."""
    kind = path.suffix.lower()
    if path.stat().st_size > BIGGEST:
        raise Refused("it's over 30 MB")
    if kind in PLAIN or kind in TABLES:
        text = decode(path.read_bytes())
        text = table(text, TABLES[kind]) if kind in TABLES else text
    else:
        with open(path, "rb"):  # a file we may not open is an OSError, not a damaged one
            pass
        if kind == ".pdf":
            text = convert("/usr/bin/osascript", "-l", "JavaScript", "-e", PDF, str(path))
        else:  # -noload: never fetch what a page links to
            extra = ["-inputencoding", "UTF-8"] if kind in (".html", ".htm") else []
            text = convert("/usr/bin/textutil", "-convert", "txt", "-stdout", "-noload", "-encoding", "UTF-8", *extra, str(path))
    if not text.strip():
        raise Refused("there is no text in it (a scan, perhaps)" if kind == ".pdf" else "there is no text in it")
    return text
