"""Bookings in a file on this computer. gcal.GoogleStore has the same methods."""
from datetime import datetime

from . import files

# A booking: id, kind (booking, block or external), start, end, status
# (confirmed, cancelled or missed), mode (times or per-day), customer, name,
# phone, title, note, by (customer or owner), late (cancelled late),
# loose (the business chose this time at short notice, so it can still be changed).


def moment(text):
    value = datetime.fromisoformat(text)
    if value.tzinfo is None:
        raise ValueError("A time needs its timezone.")
    return value


class Conflict(Exception):
    """Someone else changed the booking first."""


class Unavailable(Exception):
    """The appointment book can't be reached."""


def same_booking(a, b):
    """The same in everything that is saved, however the times are written."""
    words = ("status", "mode", "customer", "name", "phone", "title", "note")
    return (all(str(a.get(k) or "") == str(b.get(k) or "") for k in words) and all(bool(a.get(k)) == bool(b.get(k)) for k in ("late", "loose"))
            and all(moment(a[k]) == moment(b[k]) for k in ("start", "end")))


class FileStore:
    where = "this computer"

    def __init__(self, path=None):
        self.path = path or files.data_dir() / "bookings.json"

    def _all(self):
        return files.read(self.path, {})

    def get(self, booking_id):
        return self._all().get(booking_id)

    def between(self, start, end, cancelled=False):
        found = [b for b in self._all().values() if moment(b["start"]) < end and moment(b["end"]) > start
                 and (cancelled or b["status"] != "cancelled")]
        return sorted(found, key=lambda b: moment(b["start"]))

    def of_customer(self, customer):
        return sorted((b for b in self._all().values() if b.get("customer") == customer), key=lambda b: moment(b["start"]))

    def busy(self, start, end, exclude=None):
        return [(moment(b["start"]), moment(b["end"])) for b in self.between(start, end) if b["id"] != exclude]

    def insert(self, booking):
        everything = self._all()
        if booking["id"] in everything:
            raise Conflict("That booking already exists.")
        files.write(self.path, everything | {booking["id"]: booking})

    def update(self, booking):
        everything = self._all()
        if booking["id"] not in everything:
            raise Conflict("That booking is gone.")
        files.write(self.path, everything | {booking["id"]: booking})
