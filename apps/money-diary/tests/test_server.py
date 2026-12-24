import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "apps/money-diary/agent")]
import money  # noqa: E402
import server  # noqa: E402,F401
from kit import mcp  # noqa: E402


class ServerTest(unittest.TestCase):
    def test_each_chat_has_its_own_diary(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(money, "PEOPLE", Path(folder)):
            def ask(ref, name, **arguments):
                with mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": ref}):
                    return mcp.call(name, arguments)
            self.assertFalse(ask("ct_a", "add_spent", amount="4.50", category="eating out", note="coffee")[1])
            self.assertIn("coffee", ask("ct_a", "entries")[0])
            self.assertNotIn("coffee", ask("ct_b", "entries")[0])
            self.assertTrue(ask("ct_b", "remove_entry", number=1)[1])
            self.assertTrue(ask("", "entries")[1])
            self.assertTrue(ask("ct_a", "add_spent", amount="lots", category="x", note="y")[1])


if __name__ == "__main__":
    unittest.main()
