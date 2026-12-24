"""Lets through one plain SELECT over the tables and columns the owner allowed.

The query is read token by token. Anything this reader doesn't know is refused, so there is
no way to hide a second statement, a comment, another schema or an unknown function in it.
Then each allowed table is put in front of the query as a list of its allowed columns only:

    WITH "orders" AS (SELECT "id", "total" FROM "main"."orders") SELECT ... FROM orders

The query sees that list and not the table, so a hidden column doesn't exist for it.
The database connection is read-only as well, see source.py.
"""
import re

from kit.mcp import Refused

LONGEST = 6000
TOKEN = re.compile(r"""(?P<space>\s+)|(?P<text>'(?:[^']|'')*')|(?P<quoted>"(?:[^"]|"")+")|(?P<number>\d+(?:\.\d*)?(?:[eE][+-]?\d+)?(?!\w)|\.\d+)
    |(?P<word>[^\W\d]\w*)|(?P<mark>::|<=|>=|<>|!=|\|\||[-+*/%(),.<>=])""", re.X)
BEFORE_BRACKET = set("""select from where and or not in exists as on over filter within group by when then else case between like any all some
    union intersect except values having limit offset distinct join left is partition order materialized interval with""".split())
FUNCTIONS = set("""count sum avg min max total round abs ceil ceiling floor coalesce nullif ifnull iif lower upper length substr substring trim ltrim rtrim
    replace instr date time datetime julianday strftime unixepoch date_trunc date_part extract to_char to_date to_timestamp make_date age now cast greatest least
    row_number rank dense_rank percent_rank ntile lag lead first_value last_value percentile_cont percentile_disc stddev variance median
    numeric decimal varchar char concat left right split_part position power sqrt mod sign""".split())
NEVER = {"into", "uescape", "pragma", "attach", "load_extension", "recursive"}
JOINS = {"natural", "using"}  # SQLite's own permission check misses a table that is joined this way


def tokens(sql):
    """[(kind, text)], with names in the form the database compares them."""
    if len(sql) > LONGEST:
        raise Refused("That query is too long.")
    if "\\" in sql or "--" in sql or "/*" in sql or "\0" in sql:
        raise Refused("Leave out comments and backslashes.")
    found, at, depth = [], 0, 0
    while at < len(sql):
        match = TOKEN.match(sql, at)
        if not match:
            raise Refused(f"I can't use {sql[at]!r} in a query. Write one plain SELECT.")
        kind, text, at = match.lastgroup, match.group(), match.end()
        if kind == "space":
            continue
        depth += (text == "(") - (text == ")")
        if depth < 0:
            break
        found.append((kind, text.lower() if kind == "word" else text[1:-1].replace('""', '"') if kind == "quoted" else text))
    if depth:
        raise Refused("The brackets in that query don't match.")
    return found


def check(sql, schemas):
    """The query's tokens, once every one of them is known to be harmless."""
    found = tokens(sql)
    if not found or found[0] not in (("word", "select"), ("word", "with")):
        raise Refused("I only read. The query has to be one SELECT.")
    for n, (kind, text) in enumerate(found):
        if kind not in ("word", "quoted"):
            continue
        after = found[n + 1][1] if n + 1 < len(found) and found[n + 1][0] == "mark" else ""
        if kind == "word" and text in JOINS:
            raise Refused("Write joins with ON.")
        if text.lower() in NEVER or text.lower().startswith(("pg_", "sqlite_")):
            raise Refused(f"{text} can't be used here.")
        if after == "." and text.lower() in schemas:
            raise Refused(f"Use table names without {text}. in front, and a short alias if a table has the same name.")
        if after == "(" and (kind == "quoted" or text not in FUNCTIONS | BEFORE_BRACKET):
            raise Refused(f"The function {text} isn't on the list of harmless ones.")
    return found


def name(text):
    return '"' + text.replace('"', '""') + '"'


def rewrite(sql, tables, schemas):
    """tables: {name in queries: (schema, real name, [allowed columns])}. Returns what may be run."""
    sql = sql.strip()
    sql = (sql[:-1] if sql.endswith(";") else sql).strip()
    found = check(sql, {s.lower() for s in schemas})
    used = {text.lower() for kind, text in found if kind in ("word", "quoted")}
    lists = [f"{name(t)} AS (SELECT {', '.join(map(name, columns))} FROM {name(schema)}.{name(real)})"
             for t, (schema, real, columns) in tables.items() if t.lower() in used and columns]
    if not lists:
        raise Refused("That query uses none of the tables the owner allowed.")
    if found[0][1] == "select":
        return f"WITH {', '.join(lists)} {sql}"
    return f"WITH {', '.join(lists)}, {sql[len('with'):].strip()}"
