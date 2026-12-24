import os
import sys
import tempfile
import unittest
from pathlib import Path
from unittest import mock

ROOT = Path(__file__).resolve().parents[3]
sys.path[:0] = [str(ROOT), str(ROOT / "apps/data-analyst/agent")]
import server  # noqa: E402,F401
from kit import mcp, store  # noqa: E402


class ServerTest(unittest.TestCase):
    def test_a_file_belongs_to_the_chat_it_was_sent_in(self):
        with tempfile.TemporaryDirectory() as folder, mock.patch.object(store, "HOME", Path(folder).resolve()):
            for name in (".relay/attachments/9f/x.csv", "files/shop.csv", "private.csv"):
                file = Path(folder) / name
                file.parent.mkdir(parents=True, exist_ok=True)
                file.write_text("name,amount\nann,3\nbob,4\n")

            def ask(ref, name, **arguments):
                with mock.patch.dict(os.environ, {"CATALEX_CONTACT_REF": ref}):
                    return mcp.call(name, arguments)
            sent = [".relay/attachments/9f/x.csv"]
            self.assertIn("data: 2 rows", ask("ct_a", "describe", files=sent)[0])
            self.assertIn("7", ask("ct_a", "query", files=sent, sql="SELECT sum(amount) FROM data")[0])
            self.assertTrue(ask("ct_b", "describe", files=sent)[1])
            self.assertEqual(ask("ct_b", "describe", files=["files/shop.csv"])[1], False)
            self.assertIn("files/shop.csv", ask("ct_b", "shared_files")[0])
            for bad in ("private.csv", "files/../private.csv", "data/agent.db", "/etc/hosts"):
                self.assertTrue(ask("ct_a", "describe", files=[bad])[1], bad)
            for sql in ("DROP TABLE data", "SELECT 1; DROP TABLE data"):
                self.assertTrue(ask("ct_a", "query", files=sent, sql=sql)[1], sql)


if __name__ == "__main__":
    unittest.main()
