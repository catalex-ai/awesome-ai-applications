"""Order Desk: exact totals, stock, simultaneous customers, own orders only."""
import json
import os
import subprocess
import sys
import tempfile
import time
import unittest
from pathlib import Path
from unittest import mock

APP = Path(__file__).resolve().parents[1]
sys.path[:0] = [str(APP / "agent"), str(APP.parents[1])]
from kit import clock, mcp, people, store  # noqa: E402
import outbox  # noqa: E402
import server  # noqa: E402


CUSTOMER = [("catalogue", {}), ("quote", {"items": []}), ("my_orders", {}), ("place_order", {"number": 1}), ("cancel_order", {"number": 1})]
SHEET = "name,option,price,stock,about\nTin of tea,Green,0.10,5,Loose leaf\nTin of tea,Black,\"1,250.55\",2,\nGift card,,20,,\n"


class OrderTest(unittest.TestCase):
    """Each chat is a reference; "boss" is the owner."""

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        for patch in (mock.patch.object(store, "HOME", self.home), mock.patch.object(people, "_acting", None), mock.patch.object(outbox, "SHOWN", 0)):
            patch.start()
            self.addCleanup(patch.stop)
        store.setting("timezone", "Asia/Kolkata")
        (self.home / "data/agent.json").write_text(json.dumps({"id": "AGENT123456", "channel": "CH"}))
        self.ok("boss", "confirm_owner", code=people.owner_code())
        self.prepare()

    def call(self, ref, name, /, **arguments):
        with mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": ref}):
            return mcp.call(name, arguments)

    def ok(self, ref, name, /, **arguments):
        text, failed = self.call(ref, name, **arguments)
        self.assertFalse(failed, text)
        return text

    def no(self, ref, name, /, **arguments):
        text, failed = self.call(ref, name, **arguments)
        self.assertTrue(failed, text)
        self.assertNotIn("fault in the tool", text)
        return text

    def deliver(self, at=None, status="delivered"):
        """Run the clock with a fake CatalEx. Returns what went out as (chat, words)."""
        sent = []

        def fake(*words, **_):
            sent.append((words[words.index("--to") + 1], words[words.index("--text") + 1]))
            return {"status": status}
        with mock.patch.object(clock, "catalex", fake):
            clock.tick_home(at or time.time() + 1)
        return sent

    def test_only_the_owner_has_owner_tools(self):
        for name, (_, spec) in mcp.TOOLS.items():
            if not spec["description"].startswith("Owner only"):
                continue
            examples = {"integer": 1, "string": "x", "boolean": True, "array": [], "object": {}}
            arguments = {k: v.get("enum", [examples[v["type"]]])[-1] for k, v in spec["inputSchema"]["properties"].items()}
            with self.subTest(name):
                self.assertIn("Only the owner", self.no("ct_a", name, **arguments))

    def test_strangers_get_no_scheduler_and_no_chat_means_no_data(self):
        self.assertFalse({"remind", "schedule_work", "scheduled", "unschedule"} & set(mcp.TOOLS))
        for name in CUSTOMER:
            self.assertIn("can't tell which chat", self.no("", name[0], **name[1]))

    def prepare(self):
        self.ok("boss", "load_catalogue", csv_text=SHEET)
        self.ok("boss", "set_shop", currency="Rs", payment="Pay on delivery")

    def stock(self, item):
        return store.one("SELECT stock FROM items WHERE id=?", item)["stock"]

    def order(self, ref="ct_a", item=1, quantity=1, **more):
        number = int(self.ok(ref, "quote", items=[{"item": item, "quantity": quantity}], **more).split()[1].strip(","))
        self.ok(ref, "place_order", number=number)
        return number

    def test_exact_total_then_yes_then_stock(self):
        text = self.ok("ct_a", "quote", items=[{"item": 1, "quantity": 3}, {"item": 2, "quantity": 1}], name="Asha")
        self.assertIn("Total: Rs 1,250.85", text)
        self.assertEqual(self.stock(1), 5)
        self.assertIn("Pay on delivery", self.ok("ct_a", "place_order", number=1))
        self.assertEqual((self.stock(1), self.stock(2)), (2, 1))
        self.assertIn("already placed", self.ok("ct_a", "place_order", number=1))
        self.assertEqual(self.stock(1), 2)
        told = self.deliver()
        self.assertEqual([r for r, _ in told], ["boss"])
        self.assertIn("1,250.85", told[0][1])

    def test_a_quote_must_be_shown_current_and_your_own(self):
        self.ok("ct_a", "quote", items=[{"item": 1, "quantity": 1}])
        with mock.patch.object(outbox, "SHOWN", 8):
            self.assertIn("very quick", self.no("ct_a", "place_order", number=1))
        self.no("ct_b", "place_order", number=1)
        self.ok("boss", "load_catalogue", csv_text=SHEET.replace("0.10", "0.20"))
        self.assertIn("has changed", self.no("ct_a", "place_order", number=1))
        self.ok("ct_a", "quote", items=[{"item": 1, "quantity": 1}])
        self.no("ct_a", "place_order", number=1)  # replaced
        with store.change() as db:
            db.execute("UPDATE orders SET made=made-3600")
        self.assertIn("older than 30", self.no("ct_a", "place_order", number=2))

    def test_the_last_ones_are_sold_once(self):
        """Six customers, each with their own server process as on CatalEx, say yes at the same moment. Two are left."""
        chats = [f"ct_{n}" for n in range(6)]
        for ref in chats:
            self.ok(ref, "quote", items=[{"item": 2, "quantity": 1}])
        with store.change() as db:
            db.execute("UPDATE orders SET made=made-60")
        runs = []
        for number, ref in enumerate(chats, 1):
            env = {**os.environ, "CATALEX_CONTACT_REF": ref, "KIT_HOME": str(self.home), "PYTHONPATH": f"{APP / 'agent'}:{APP.parents[1]}"}
            runs.append(subprocess.Popen([sys.executable, "-c", f"import server; from kit import mcp; print(mcp.call('place_order', {{'number': {number}}})[1])"],
                                         env=env, stdout=subprocess.PIPE, text=True))
        failed = [r.communicate(timeout=30)[0].strip() for r in runs]
        self.assertEqual((failed.count("False"), failed.count("True"), self.stock(2)), (2, 4, 0))

    def test_not_enough_stock_changes_nothing(self):
        self.assertIn("Only 2 of Tin of tea (Black)", self.no("ct_a", "quote", items=[{"item": 2, "quantity": 3}]))
        self.ok("ct_a", "quote", items=[{"item": 1, "quantity": 2}, {"item": 2, "quantity": 2}])
        self.order("ct_b", 2, 1)
        self.assertIn("Only 1", self.no("ct_a", "place_order", number=1))
        self.assertEqual((self.stock(1), self.stock(2)), (5, 1))

    def test_customers_see_and_cancel_only_their_own(self):
        number = self.order(quantity=2, name="Asha")
        self.assertEqual(self.ok("ct_b", "my_orders"), "No orders in this chat.")
        self.no("ct_b", "cancel_order", number=number)
        self.assertIn("Tin of tea", self.ok("ct_a", "my_orders"))
        self.ok("ct_a", "cancel_order", number=number)
        self.ok("ct_a", "cancel_order", number=number)
        self.assertEqual(self.stock(1), 5)
        number = self.order()
        self.ok("boss", "set_order", number=number, state="accepted")
        self.assertIn("The shop has to decide", self.no("ct_a", "cancel_order", number=number))
        self.ok("boss", "cancel_order", number=number)
        self.assertEqual(self.stock(1), 5)
        self.no("boss", "set_order", number=number, state="ready")

    def test_updates_reach_the_customer_only_after_approval(self):
        number = self.order()
        self.deliver()
        self.assertIn("Draft 1", self.ok("boss", "set_order", number=number, state="ready", message="Ready to collect"))
        self.assertEqual(self.deliver(), [])
        self.assertNotIn("collect", self.ok("ct_a", "my_orders"))
        self.ok("boss", "approve", draft=1)
        self.assertIn("not sent yet", self.ok("boss", "undelivered"))
        self.assertIn("Ready to collect", self.ok("ct_a", "my_orders"))
        self.assertEqual(self.deliver(), [("ct_a", f"Order {number}: Ready to collect")])
        self.assertEqual(self.ok("boss", "undelivered"), "Everything sent so far arrived.")
        self.assertIn("already ready", self.no("boss", "set_order", number=number, state="accepted"))
        self.ok("boss", "message_customer", number=number, text="Sorry, late")
        self.ok("boss", "cancel_order", number=number)
        self.no("boss", "approve", draft=2)

    def test_bad_catalogues_change_nothing(self):
        for bad in ("name\nTea", "name,price\nTea,free", "name,price\nTea,-1", "name,price\nTea,1.999", "name,price\n,5", "name,price\nTea,1\ntea,2",
                    "name,price,stock\nTea,1,2.5", "name,price\nTea,1,2", "name,price,colour\nTea,1,red", "name,price\n"):
            with self.subTest(bad):
                self.no("boss", "load_catalogue", csv_text=bad)
        self.assertIn("Gift card, Rs 20.00, available", self.ok("ct_a", "catalogue"))
        self.ok("boss", "load_catalogue", csv_text="name,price,stock\nMug,5,0")
        text = self.ok("ct_a", "catalogue")
        self.assertIn("Mug, Rs 5.00, sold out", text)
        self.assertNotIn("Gift card", text)

    def test_bad_orders(self):
        for items in ([], [{"item": 1}], [{"item": 1, "quantity": 0}], [{"item": 1, "quantity": -2}], [{"item": 1, "quantity": 1.5}], [{"item": 99, "quantity": 1}],
                      [{"item": 3, "quantity": 60}, {"item": 3, "quantity": 60}]):
            self.no("ct_a", "quote", items=items)
        for _ in range(3):
            self.order(item=3)
        self.ok("ct_a", "quote", items=[{"item": 3, "quantity": 1}])
        self.assertIn("already has 3 open orders", self.no("ct_a", "place_order", number=store.one("SELECT max(id) AS n FROM orders")["n"]))

    def test_day_sheet(self):
        first, second = self.order(quantity=2, name="Asha"), self.order("ct_b", 2, 1)
        self.ok("ct_b", "cancel_order", number=second)
        self.ok("boss", "mark_paid", number=first)
        sheet = self.ok("boss", "day_sheet")
        for part in ("1 orders, Rs 0.20. Paid: Rs 0.20. Cancelled: 1.", "2 x Tin of tea (Green)", "Tin of tea (Black): 2"):
            self.assertIn(part, sheet)
        self.assertIn("0 orders", self.ok("boss", "day_sheet", date="2020-01-01"))
        self.no("boss", "day_sheet", date="yesterday")


if __name__ == "__main__":
    unittest.main()
