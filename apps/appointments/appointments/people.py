"""Customers: who they are on WhatsApp, and the name and phone the business knows."""
import re
import secrets

from . import files
from .settings import Invalid, phone as parse_phone

REF = re.compile(r"[A-Za-z0-9_-]{1,128}")


def clean_name(value):
    name = " ".join(str(value).split())
    if not name or len(name) > 80 or not name.isprintable():
        raise Invalid("Give a name of up to 80 characters.")
    return name


class People:
    def __init__(self, path=None):
        self.path = path or files.data_dir() / "customers.json"

    def all(self):
        return files.read(self.path, {})

    def get(self, customer):
        return self.all().get(customer, {})

    def ids(self, customer):
        """Every ID this customer's bookings may carry."""
        return {customer, *self.get(customer).get("also", [])}

    def current(self, customer):
        return self.get(customer).get("merged_into", customer)

    def _save(self, customer, record):
        files.write(self.path, self.all() | {customer: record})
        return customer

    def _by(self, field, value):
        return next((c for c, record in self.all().items() if value and record.get(field) == value), None)

    def identify(self, ref, details):
        """The customer CatalEx says is writing. The phone number comes from
        WhatsApp, so it also links bookings the owner made for that number."""
        if not REF.fullmatch(ref or ""):
            raise Invalid("Unknown person.")
        try:
            number = parse_phone(details.get("phone") or "")
        except Invalid:
            number = None
        customer = self._by("ref", ref)
        if customer and number and self.get(customer).get("phone") not in (None, number):
            # The same chat now has another number: a different person's bookings
            # must not follow it.
            self._save(customer, {k: v for k, v in self.get(customer).items() if k != "ref"})
            customer = None
        known = self._by("phone", number)
        if known and customer and known != customer:
            # They wrote before their number was known, and the owner booked for
            # that number meanwhile: one person, so one record sees both.
            old = self.get(known)
            self._save(known, {"merged_into": customer})
            mine = self.get(customer)
            self._save(customer, old | mine | {"also": [*mine.get("also", []), *old.get("also", []), known]})
        elif known:
            customer = known
        customer = customer or "c" + secrets.token_hex(8)
        before = self.get(customer)
        record = before | {"ref": ref}
        if number:
            record["phone"] = number
        if isinstance(details.get("short_name"), str) and details["short_name"].strip():
            record["short_name"] = " ".join(details["short_name"].split())[:80]
        if record != before:
            self._save(customer, record)
        return customer

    def for_owner(self, name, phone=None):
        """The customer an owner books for: by phone, else a new record."""
        number = parse_phone(phone) if phone else None
        customer = self._by("phone", number) or "c" + secrets.token_hex(8)
        record = self.get(customer) | {"name": clean_name(name)}
        if number:
            record["phone"] = number
        return self._save(customer, record)

    def set_name(self, customer, name):
        self._save(customer, self.get(customer) | {"name": clean_name(name)})

    def set_phone(self, customer, phone):
        number = parse_phone(phone)
        other = self._by("phone", number)
        if other and other != customer:
            return other
        if self.get(customer).get("ref") and self.get(customer).get("phone") not in (None, number):
            raise Invalid("That number comes from the customer's own WhatsApp, so it can't be changed here.")
        self._save(customer, self.get(customer) | {"phone": number})
        return customer

    def find(self, query):
        words = str(query).lower().split()
        digits = re.sub(r"\D", "", str(query))
        found = []
        for customer, record in self.all().items():
            if "merged_into" in record:
                continue
            text = f"{record.get('name', '')} {record.get('short_name', '')}".lower()
            if (words and all(w in text for w in words)) or (len(digits) >= 3 and digits in record.get("phone", "")):
                found.append({"customer_id": customer, "name": record.get("name") or record.get("short_name", ""),
                              "phone": record.get("phone", ""), "can_be_messaged": bool(record.get("ref"))})
        return found[:50]
