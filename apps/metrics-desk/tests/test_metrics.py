"""Metrics Desk: what the query guard stops, who sees what, periods, reports and alerts.

The PostgreSQL tests use a stand-in for psql. To run them on a real server as well:
DESK_TEST_POSTGRES=/folder/with/initdb python3 -m unittest ...
"""
import json
import os
import re
import sqlite3
import subprocess
import sys
import tempfile
import time
import unittest
from datetime import date, timedelta
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "apps/metrics-desk/agent")]
from kit import clock, keys, mcp, people, store  # noqa: E402
import guard  # noqa: E402
import ranges  # noqa: E402
import server  # noqa: E402,F401
import source  # noqa: E402

TODAY = date.today()
SHOP = """
CREATE TABLE customers(id INTEGER PRIMARY KEY, full_name TEXT, email TEXT, region TEXT, ref TEXT, password_hash TEXT);
CREATE TABLE orders(id INTEGER PRIMARY KEY, customer_id INTEGER, total REAL, status TEXT, created_at TEXT, epoch INTEGER);
CREATE TABLE salaries(id INTEGER, amount REAL);
CREATE TABLE products(id INTEGER, name TEXT);
INSERT INTO customers VALUES(1,'Ana Example','ana@example.test','North','+44 7700 900001','x'),(2,'Bo Example','bo@example.test','South','+44 7700 900002','y');
INSERT INTO salaries VALUES(1,99999);
"""


class Desk(unittest.TestCase):
    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.shop = Path(folder.name) / "shop.db"
        with sqlite3.connect(self.shop) as db:
            db.executescript(SHOP)
            ago = lambda n: str(TODAY - timedelta(days=n)) + " 10:00:00"  # noqa: E731
            db.executemany("INSERT INTO orders VALUES(?,?,?,?,?,?)", [(1, 1, 10.5, "paid", ago(1), 1), (2, 1, 5, "paid", ago(2), 1), (3, 2, 20, "paid", ago(40), 1), (4, 2, 7, "refunded", ago(3), 1)])
        db.close()
        for patch in (mock.patch.object(store, "HOME", Path(folder.name) / "home"), mock.patch.object(people, "_acting", None), mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": "ct_owner"})):
            patch.start()
            self.addCleanup(patch.stop)
        store.setting("timezone", clock.local_zone())
        with store.change() as db:
            db.execute("INSERT INTO kit_owner VALUES('ct_owner')")
        with mock.patch("builtins.print"):
            source.main(["sqlite", str(self.shop)])

    def as_(self, ref):
        return mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": ref})

    def ok(self, name, /, **arguments):
        text, failed = mcp.call(name, arguments)
        self.assertFalse(failed, text)
        return text

    def refused(self, name, /, **arguments):
        text, failed = mcp.call(name, arguments)
        self.assertTrue(failed, text)
        self.assertNotIn("fault in the tool", text)
        return text

    def ready(self):
        self.ok("allow_table", table="orders")
        self.ok("allow_table", table="customers")

    def define(self, **more):
        return self.ok("define_metric", **{**dict(name="Active customers", means="Customers with at least one paid order in the period.", value="count(DISTINCT o.customer_id)",
                                                  tables="orders o JOIN customers c ON c.id = o.customer_id", date_column="o.created_at", only="o.status = 'paid' OR o.status = 'x'",
                                                  unit="people", splits={"region": "c.region"}), **more})


class ReadOnlyTest(Desk):
    def test_nothing_is_readable_until_allowed(self):
        self.assertIn("none of the tables", self.refused("query", sql="SELECT * FROM orders", question="x"))
        self.assertIn("orders: not allowed", self.ok("look_at_database"))

    def test_personal_and_secret_columns_are_hidden_by_name_and_by_content(self):
        text = self.ok("allow_table", table="customers")
        self.assertIn("Shown: id, region.", text)
        self.assertIn("ref (holds phone numbers)", text)
        self.assertIn("Shown: id, name.", self.ok("allow_table", table="products"))
        self.assertEqual(self.ok("query", sql="SELECT * FROM customers ORDER BY id DESC", question="x").splitlines()[:2], ["id | region", "2 | South"])
        for sql in ("SELECT email FROM customers", "SELECT count(*) FROM customers WHERE email LIKE 'ana%'", "SELECT id FROM customers ORDER BY email"):
            self.refused("query", sql=sql, question="x")
        self.ok("show_column", table="customers", column="email", show=True)
        self.assertIn("ana@example.test", self.ok("query", sql="SELECT email FROM customers", question="x"))
        self.assertIn("never shown", self.refused("show_column", table="customers", column="password_hash", show=True))

    def test_queries_that_try_to_get_out_are_refused(self):
        self.ready()
        for sql in ("DELETE FROM orders", "SELECT 1 FROM orders; DELETE FROM orders", "SELECT * FROM salaries, orders", "SELECT amount FROM main.salaries, orders",
                    "WITH s AS (SELECT * FROM salaries) SELECT * FROM s, orders", "SELECT o.id FROM orders o JOIN salaries s ON s.id=o.id", "SELECT sql FROM sqlite_master, orders",
                    "SELECT email FROM main.customers, orders", 'SELECT email FROM "main"."customers", orders', "SELECT load_extension('x') FROM orders", "SELECT readfile('/etc/passwd') FROM orders",
                    "SELECT id FROM orders -- x", "SELECT id /* x */ FROM orders", "SELECT id FROM orders) UNION (SELECT 1", "WITH x AS (SELECT 1) DELETE FROM orders", "PRAGMA table_info(orders)",
                    "ATTACH 'x' AS y", "SELECT * FROM pragma_table_info('customers'), orders", "SELECT \\! FROM orders", "SELECT [id] FROM orders", "SELECT id FROM orders o, json_each('[1]')",
                    "WITH orders AS (SELECT * FROM salaries) SELECT * FROM orders", "SELECT (SELECT max(amount) FROM salaries) FROM orders", "SELECT id FROM orders NATURAL JOIN salaries", "SELECT o.id FROM orders o JOIN salaries USING(id)", "SELECT o.id FROM orders o, salaries",
                    "WITH RECURSIVE n(x) AS (SELECT 1) SELECT 1 FROM orders", "WITH n AS (SELECT 1 AS x FROM orders UNION ALL SELECT x+1 FROM n) SELECT count(*) FROM n",
                    "SELECT $1 FROM orders", "SELECT zeroblob(1000000000) FROM orders", ""):
            with self.subTest(sql):
                self.refused("query", sql=sql, question="x")
        with sqlite3.connect(self.shop) as db:
            self.assertEqual(db.execute("SELECT count(*) FROM orders").fetchone()[0], 4)
        db.close()

    def test_the_connection_itself_refuses_too(self):
        self.ready()
        tables = source.allowed()
        for sql in ("DELETE FROM orders", "SELECT email FROM customers", "SELECT amount FROM salaries", "SELECT count(*) FROM salaries", "SELECT * FROM sqlite_master", "SELECT o.id FROM orders o, salaries",
                    "SELECT load_extension('x')", "PRAGMA query_only=OFF", "ATTACH ':memory:' AS m", "CREATE TEMP TABLE t(x)"):
            with self.subTest(sql), self.assertRaises(mcp.Refused):
                source.sqlite(sql, tables)
        with self.assertRaises(mcp.Refused):  # even with no list of tables
            source.sqlite("DELETE FROM orders")

    def test_ordinary_questions_work(self):
        self.ready()
        for sql, first in (("SELECT status, count(*) n FROM orders GROUP BY status ORDER BY n DESC", "paid | 3"), ("WITH big AS (SELECT * FROM orders WHERE total > 8) SELECT count(*) FROM big;", "2"),
                           ("SELECT max(total) FROM orders WHERE status IN ('paid','it''s; fine')", "20.0"),
                           ("SELECT c.region, sum(o.total) FILTER (WHERE o.status='paid') FROM orders o JOIN customers c ON c.id=o.customer_id GROUP BY 1 ORDER BY 1", "North | 15.5"),
                           ("SELECT id, rank() OVER (ORDER BY total DESC) FROM orders ORDER BY 2 LIMIT 1", "3 | 1")):
            with self.subTest(sql):
                self.assertEqual(self.ok("query", sql=sql, question="x").splitlines()[1], first)

    def test_time_and_row_limits(self):
        self.ready()
        with mock.patch.object(source, "ROWS", 2):
            self.assertEqual(len(source.query("SELECT id FROM orders", 2)[1]), 2)
            self.assertTrue(source.query("SELECT id FROM orders", 2)[2])
        with mock.patch.object(source, "SECONDS", 0.2):
            start = time.time()
            self.assertIn("so I stopped it", self.refused("query", question="x", sql="SELECT count(*) FROM " + ", ".join(f"orders o{n}" for n in range(20))))
            self.assertLess(time.time() - start, 5)

    def test_another_database_starts_with_nothing_allowed(self):
        self.ready()
        other = self.shop.with_name("other.db")
        sqlite3.connect(other).execute("CREATE TABLE orders(id, email)").connection.close()
        with mock.patch("builtins.print"):
            source.main(["sqlite", str(self.shop)])
            self.assertTrue(source.allowed())
            source.main(["sqlite", str(other)])
        self.assertEqual(source.allowed(), {})


class MetricTest(Desk):
    def test_a_metric_is_worked_out_the_same_way_every_time(self):
        self.ready()
        self.assertIn(": 1 people", self.define())
        text = self.ok("measure", name="active CUSTOMERS", period="last 30 days", compare=True)
        self.assertIn("Active customers: 1 people", text)
        self.assertIn(ranges.words(TODAY - timedelta(days=30), TODAY), text)
        self.assertIn("Before,", text)
        self.assertIn("at least one paid order", text)
        self.assertIn("- North: 1 people", self.ok("measure", name="Active customers", split="region"))
        self.assertIn("by month", self.ok("measure", name="Active customers", every="month", period="last 60 days"))
        self.assertIn("count(DISTINCT o.customer_id)", self.ok("show_query"))
        self.assertIn("can't be split", self.refused("measure", name="Active customers", split="c.email"))
        self.assertIn("Defined so far: Active customers", self.refused("measure", name="Churn"))

    def test_definitions_that_would_mislead_are_refused(self):
        self.ready()
        bad = dict(name="Sales", means="Money in.", value="sum(total)", tables="orders", date_column="created_at")
        self.assertIn("into dates", self.refused("define_metric", **{**bad, "date_column": "epoch"}))
        self.assertIn("brackets", self.refused("define_metric", **{**bad, "only": "1=1) OR (1=1"}))
        self.assertIn("isn't a number", self.refused("define_metric", **{**bad, "value": "max(status)"}))
        self.refused("define_metric", **{**bad, "tables": "salaries"})
        self.assertIn("Saved", self.ok("define_metric", **bad))
        self.assertIn("Changed", self.ok("define_metric", **{**bad, "only": "status='paid'", "means": "Money in, without refunds."}))
        self.assertEqual(self.ok("metrics").count("Sales"), 1)
        self.assertEqual(store.one("SELECT count(*) n FROM desk_metrics")["n"], 2)  # the old meaning is kept

    def test_periods(self):
        day = date(2026, 5, 20)  # a Wednesday
        for text, first, end in (("today", "2026-05-20", "2026-05-21"), ("yesterday", "2026-05-19", "2026-05-20"), ("last 7 days", "2026-05-13", "2026-05-20"), ("this week", "2026-05-18", "2026-05-21"),
                                 ("last week", "2026-05-11", "2026-05-18"), ("Last Month", "2026-04-01", "2026-05-01"), ("last quarter", "2026-01-01", "2026-04-01"), ("this year", "2026-01-01", "2026-05-21"),
                                 ("last year", "2025-01-01", "2026-01-01"), ("2026-02-01 to 2026-02-28", "2026-02-01", "2026-03-01")):
            self.assertEqual(tuple(map(str, ranges.between(text, day))), (first, end), text)
        self.assertEqual(tuple(map(str, ranges.before("this month", day))), ("2026-04-01", "2026-04-21"))
        self.assertEqual(tuple(map(str, ranges.before("last quarter", day))), ("2025-10-01", "2026-01-01"))
        self.assertEqual(tuple(map(str, ranges.before("this month", date(2026, 3, 31)))), ("2026-02-01", "2026-03-01"))
        self.assertEqual(str(ranges.between("last month", date(2026, 1, 5))[0]), "2025-12-01")
        for bad in ("soon", "last 0 days", "2026-02-30 to 2026-03-01", "2026-03-02 to 2026-03-01", "' OR 1=1"):
            with self.assertRaises(mcp.Refused):
                ranges.between(bad, day)


class PeopleTest(Desk):
    def test_strangers_see_nothing_and_readers_only_metrics(self):
        self.ready()
        self.define()
        with self.as_("ct_stranger"):
            for name, arguments in (("metrics", {}), ("measure", {"name": "Active customers"}), ("query", {"sql": "SELECT 1 FROM orders", "question": "x"}), ("show_query", {}), ("look_at_database", {}),
                                    ("allow_table", {"table": "salaries"}), ("planned", {}), ("let_in", {"name": "Me"}), ("readers", {}), ("run_report", {"number": 1})):
                self.refused(name, **arguments)
        code = re.search(r"[A-Z2-9]{4}-[A-Z2-9]{4}", self.ok("let_in", name="Sam"))[0]
        self.ok("measure", name="Active customers")
        with self.as_("ct_sam"):
            self.refused("use_code", code="AAAA-AAAA")
            self.ok("use_code", code=code.lower())
            self.ok("measure", name="Active customers")
            self.refused("query", sql="SELECT 1 FROM orders", question="x")
            self.refused("define_metric", name="X y", means="x", value="count(*)", tables="orders")
            self.assertIn("no such answer", self.refused("show_query", answer=1))  # the owner's
            self.ok("schedule_report", metric_names=["Active customers"], period="yesterday", at="09:00")
        with self.as_("ct_other"):
            self.refused("use_code", code=code)
        self.assertEqual(self.ok("planned"), "No reports or alerts.")
        self.refused("stop", kind="report", number=1)
        self.ok("readers", remove="sam")
        self.assertEqual(store.rows("SELECT * FROM kit_jobs"), [])
        with self.as_("ct_sam"):
            self.refused("metrics")

    def test_the_kits_own_scheduler_is_not_offered(self):
        self.assertFalse({"remind", "schedule_work", "scheduled", "unschedule"} & set(mcp.TOOLS))


class ReportTest(Desk):
    def setUp(self):
        super().setUp()
        self.ready()
        self.define()
        (store.HOME / "data/agent.json").write_text(json.dumps({"id": "AGENT123456", "channel": "CH"}))

    def order(self, number, day=None):
        with sqlite3.connect(self.shop) as db:
            db.execute("INSERT INTO orders VALUES(?,1,1,'paid',?,1)", (number, str(day or TODAY)))
        db.close()

    def test_a_report_arrives_as_it_was_worked_out(self):
        self.assertIn("at 09:00 mon-fri", self.ok("schedule_report", metric_names=["active customers"], period="yesterday", at="09:00", days="mon-fri"))
        with store.change() as db:
            db.execute("UPDATE kit_jobs SET next=?", (time.time() - 5,))
        sent = []

        def catalex(*words, text=None, **_):
            if words[:2] == ("chats", "send"):
                with self.as_("ct_scheduled"):
                    self.ok("act_for", ticket=text.split("ticket ")[1].split("\n")[0])
                    answer = self.ok("run_report", number=int(re.search(r"with number (\d+)", text)[1]))
                people._acting = None
                return {"events": [{"payload": {"text": answer, "final": True}}]}
            sent.append(words)
            return {"id": "C", "status": "delivered"}
        with mock.patch.object(clock, "catalex", catalex):
            self.assertEqual(clock.tick_home(), [(1, "delivered")])
        self.assertIn("Active customers: 1 people", sent[-1][sent[-1].index("--text") + 1])
        self.ok("stop", kind="report", number=1)
        self.assertEqual(store.rows("SELECT * FROM kit_jobs"), [])

    def test_a_bad_time_leaves_nothing_behind(self):
        self.refused("schedule_report", metric_names=["Active customers"], period="yesterday", at="9am")
        self.refused("set_alert", name="Active customers", side="above", line=3, times="09:00,late")
        self.assertEqual((store.rows("SELECT * FROM kit_jobs"), store.rows("SELECT * FROM desk_alerts"), store.rows("SELECT * FROM desk_reports")), ([], [], []))

    def test_an_alert_speaks_once_per_crossing(self):
        self.ok("define_metric", name="Orders", means="Paid orders.", value="count(*)", tables="orders", date_column="created_at", only="status='paid'")
        text = self.ok("set_alert", name="Orders", side="above", line=1, period="today", times="09:00,17:00")
        self.assertIn("Orders: 0", text)
        messages = lambda: [r["body"] for r in store.rows("SELECT body FROM kit_jobs WHERE kind='text'")]  # noqa: E731
        self.ok("check_alert", number=1)
        self.assertEqual(messages(), [])
        self.order(10), self.order(11)
        self.assertIn("just crossed", self.ok("check_alert", number=1))
        self.assertIn("said before", self.ok("check_alert", number=1))
        self.assertEqual(len(messages()), 1)
        self.assertIn("Orders went above 1.", messages()[0])
        with sqlite3.connect(self.shop) as db:
            db.execute("DELETE FROM orders WHERE id=11")
        db.close()
        self.ok("check_alert", number=1)
        self.order(12)
        self.ok("check_alert", number=1)
        self.assertEqual(len(messages()), 2)
        self.assertIn("Alert 1: Orders", self.ok("planned"))
        self.ok("remove_metric", name="Orders")
        self.assertEqual(store.rows("SELECT * FROM kit_jobs WHERE kind='ask'"), [])


FAKE_PSQL = """#!/bin/sh
printf '%s\\n' "$*" >"$HOME/argv"; env >"$HOME/env"; cat >"$HOME/stdin.$(ls "$HOME" | wc -l | tr -d ' ')"
case "$(cat "$HOME"/stdin.*)" in *boom*) echo 'psql:<stdin>:7: ERROR:  column "email" does not exist' >&2; exit 3 ;; esac
printf 'nspname,b\\npublic,\\342\\220\\200\\nsecret,"x,y"\\n'
"""


class PostgresTest(Desk):
    LOGIN = {"host": "db.example.test", "port": "5432", "dbname": "shop", "user": "reader", "password": "pa'ss word", "sslmode": "require"}

    def setUp(self):
        super().setUp()
        self.bin = Path(tempfile.mkdtemp())
        self.addCleanup(lambda: subprocess.run(["rm", "-rf", str(self.bin)]))
        (self.bin / "psql").write_text(FAKE_PSQL)
        (self.bin / "psql").chmod(0o755)
        for patch in (mock.patch.object(keys, "load", lambda _: self.LOGIN), mock.patch.object(source, "psql", lambda: str(self.bin / "psql")), mock.patch.dict(os.environ, {"HOME": str(self.bin)})):
            patch.start()
            self.addCleanup(patch.stop)
        store.setting("database", "postgres")
        with store.change() as db:
            db.execute("INSERT INTO desk_columns VALUES('orders','public','orders','id',0,1,''),('orders','public','orders','email',1,0,'personal')")

    def test_the_login_is_never_on_the_command_line_and_the_server_is_told_read_only(self):
        columns, rows, more, _ = source.query("SELECT id FROM orders")
        self.assertEqual((columns, rows, more), (["nspname", "b"], [["public", None], ["secret", "x,y"]], False))
        self.assertNotIn("pa'ss", (self.bin / "argv").read_text())
        self.assertNotIn("reader", (self.bin / "argv").read_text())
        self.assertIn("PGPASSWORD=pa'ss word", (self.bin / "env").read_text())
        script = max(self.bin.glob("stdin.*"), key=lambda p: p.stat().st_mtime_ns).read_text()
        self.assertLess(script.index("READ ONLY"), script.index("DECLARE desk_rows"))
        self.assertIn('FOR WITH "orders" AS (SELECT "id" FROM "public"."orders") SELECT id FROM orders;', script)
        self.assertIn("FETCH FORWARD 201", script)
        self.assertIn("statement_timeout = 15000", script)

    def test_schemas_and_shell_escapes_are_refused_before_the_server(self):
        for sql in ("SELECT * FROM secret.pay, orders", "SELECT * FROM pg_shadow, orders", "SELECT query_to_xml('select 1',true,true,'') FROM orders", "SELECT id FROM orders\n\\! touch x",
                    "SELECT id FROM orders; COMMIT", "SELECT $$x$$ FROM orders", "SELECT U&\"x\" FROM orders", "SELECT pg_sleep(99) FROM orders", "SELECT * INTO x FROM orders", 'SELECT "lo_export"(1) FROM orders',
                    "SELECT * FROM shop.secret.pay, orders"):
            with self.subTest(sql), self.assertRaises(mcp.Refused):
                source.query(sql)

    def test_errors_are_explained(self):
        with self.assertRaisesRegex(mcp.Refused, "may be hidden"):
            source.query("SELECT boom FROM orders")

    @unittest.skipUnless(os.environ.get("DESK_TEST_POSTGRES"), "needs a PostgreSQL server")
    def test_on_a_real_server(self):
        tools, data = Path(os.environ["DESK_TEST_POSTGRES"]), self.bin / "pg"
        quiet = dict(check=True, stdout=subprocess.DEVNULL, stderr=subprocess.DEVNULL)
        subprocess.run([tools / "initdb", "-D", data, "-U", "boss", "-A", "trust"], **quiet)
        subprocess.run([tools / "pg_ctl", "-D", data, "-w", "-o", f"-p 55439 -c listen_addresses=127.0.0.1 -k {self.bin}", "start"], **quiet)
        self.addCleanup(subprocess.run, [tools / "pg_ctl", "-D", data, "-m", "immediate", "stop"], stdout=subprocess.DEVNULL)
        login = {"host": "127.0.0.1", "port": "55439", "dbname": "postgres", "user": "boss", "password": "x", "sslmode": "disable"}
        real = next(p for p in source.PLACES if os.access(p, os.X_OK))
        subprocess.run([real, "-q", "-h", "127.0.0.1", "-p", "55439", "-U", "boss", "postgres"], text=True, check=True, input="""
            CREATE TABLE orders(id int, total numeric, status text, created_at timestamptz, email text); CREATE SCHEMA secret; CREATE TABLE secret.pay(x int); INSERT INTO secret.pay VALUES(7);
            CREATE FUNCTION wipe() RETURNS int LANGUAGE sql AS 'DELETE FROM public.orders; SELECT 1'; CREATE VIEW wiper AS SELECT wipe() AS n;
            INSERT INTO orders SELECT n, n*1.5, 'paid', now() - n * interval '1 day', 'p' || n || '@example.test' FROM generate_series(1,300) n;""")
        with mock.patch.object(keys, "load", lambda _: login), mock.patch.object(source, "psql", lambda: real):  # as a superuser, the worst case
            self.assertIn("Hidden: email", self.ok("allow_table", table="orders"))
            self.assertIn("allowed", self.ok("look_at_database"))
            self.assertIn("Test,", self.ok("define_metric", name="Sales", means="Money.", value="sum(total)", tables="orders", date_column="created_at", only="status='paid'"))
            self.assertIn("by month", self.ok("measure", name="Sales", every="month", period="last 60 days"))
            self.assertIn("week", self.ok("measure", name="Sales", every="week", period="last 20 days"))
            columns, rows, more, _ = source.query("SELECT * FROM orders ORDER BY id DESC")
            self.assertEqual((columns, len(rows), more, rows[0][0]), (["id", "total", "status", "created_at"], 200, True, "300"))
            self.assertIn("hidden", self.refused("query", sql="SELECT email FROM orders", question="x"))
            self.assertIn("without", self.refused("query", sql="SELECT x FROM secret.pay, orders", question="x"))
            self.refused("query", sql="SELECT x FROM pay, orders", question="x")
            for sql in ("DELETE FROM public.orders", "WITH d AS (DELETE FROM public.orders RETURNING 1) SELECT 1", 'SELECT * FROM public.wiper', "SELECT pg_sleep(1) FROM generate_series(1,99)"):
                with self.subTest(sql), mock.patch.object(source, "SECONDS", 1), self.assertRaises(mcp.Refused):
                    source.postgres(sql)
            self.assertEqual(source.postgres("SELECT count(*) FROM public.orders")[1], [["300"]])


if __name__ == "__main__":
    unittest.main()
