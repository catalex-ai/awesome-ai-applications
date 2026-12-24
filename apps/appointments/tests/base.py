import os
import tempfile
import unittest
from datetime import datetime
from pathlib import Path
from zoneinfo import ZoneInfo

from appointments import files, settings
from appointments.desk import Desk

IST = ZoneInfo("Asia/Kolkata")


class Case(unittest.TestCase):
    """A fresh data folder and a clock standing at Monday 4 January 2027, 8:00."""

    zone = IST
    business = {"name": "Sunrise Studio", "timezone": "Asia/Kolkata", "days": "mon-sat", "max-upcoming": 20, "reminder-hours": 0}

    def setUp(self):
        folder = tempfile.TemporaryDirectory()
        self.addCleanup(folder.cleanup)
        self.home = Path(folder.name).resolve()
        before = os.environ.get("APPOINTMENTS_HOME")
        os.environ["APPOINTMENTS_HOME"] = str(self.home)
        self.addCleanup(lambda: os.environ.pop("APPOINTMENTS_HOME") if before is None else os.environ.update(APPOINTMENTS_HOME=before))
        self.clock = datetime(2027, 1, 4, 8, 0, tzinfo=self.zone)
        settings.save(settings.merge(settings.defaults(), self.business))
        self.desk = Desk(now=lambda: self.clock)

    def set(self, **changes):
        settings.save(settings.merge(settings.load(), {k.replace("_", "-"): v for k, v in changes.items()}))

    def customer(self, ref="ct_asha", phone="+15550100001", name="Asha"):
        customer = self.desk.people.identify(ref, {"phone": phone, "short_name": name} if phone else {})
        self.desk.people.set_name(customer, name)
        return customer

    def book(self, customer, start):
        offer = self.desk.propose(customer, "book", start)
        self.assertIn("proposal_id", offer, offer)
        result = self.desk.confirm(customer, offer["proposal_id"])
        self.assertTrue(result["done"], result)
        return result["booking"]["booking_id"]

    def read(self, name):
        return files.read(self.home / "data" / name, None)
