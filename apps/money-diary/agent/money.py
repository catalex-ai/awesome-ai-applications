"""The money diary: one small CSV per person, added up exactly.

  python3 money.py PERSON add AMOUNT CATEGORY "NOTE" [YYYY-MM-DD]   money spent
  python3 money.py PERSON income AMOUNT "NOTE" [YYYY-MM-DD]         money received
  python3 money.py PERSON month [YYYY-MM]      totals by category, against budgets
  python3 money.py PERSON list [YYYY-MM]       every entry, with its number
  python3 money.py PERSON remove NUMBER        delete one entry
  python3 money.py PERSON budget CATEGORY AMOUNT   monthly budget (0 removes it)
"""
import csv
import json
import re
import sys
from datetime import date
from decimal import Decimal, InvalidOperation
from pathlib import Path

PEOPLE = Path(__file__).resolve().parent / "people"
FIELDS = ["id", "date", "kind", "amount", "category", "note"]


def stop(message):
    print(message)
    sys.exit(1)


def money(text):
    try:
        value = Decimal(str(text).replace(",", ""))
    except InvalidOperation:
        value = None
    if value is None or not value.is_finite() or value < 0 or value > 10**12:
        stop(f"{text!r} isn't an amount. Use a plain number such as 12.50.")
    return value.quantize(Decimal("0.01"))


def day(text):
    try:
        return date.fromisoformat(text).isoformat()
    except ValueError:
        stop(f"{text!r} isn't a date. Use YYYY-MM-DD.")


def month(text):
    if not re.fullmatch(r"\d{4}-(0[1-9]|1[0-2])", text):
        stop(f"{text!r} isn't a month. Use YYYY-MM.")
    return text


class Diary:
    def __init__(self, person):
        if not re.fullmatch(r"[A-Za-z0-9_-]{1,80}", person):
            stop("That isn't a person reference.")
        self.folder = PEOPLE / person
        self.entries, self.budgets = self.folder / "money.csv", self.folder / "budgets.json"

    def rows(self):
        if not self.entries.exists():
            return []
        with self.entries.open(newline="", encoding="utf-8") as f:
            return list(csv.DictReader(f))

    def write(self, rows):
        self.folder.mkdir(parents=True, exist_ok=True)
        draft = self.entries.with_suffix(".tmp")
        with draft.open("w", newline="", encoding="utf-8") as f:
            out = csv.DictWriter(f, FIELDS)
            out.writeheader()
            out.writerows(rows)
        draft.replace(self.entries)

    def add(self, kind, amount, category, note, when=None):
        rows = self.rows()
        row = {"id": str(max((int(r["id"]) for r in rows), default=0) + 1), "date": day(when) if when else date.today().isoformat(),
               "kind": kind, "amount": str(money(amount)), "category": category.strip().lower() or "other", "note": note}
        self.write(rows + [row])
        return "Saved " + self.line(row)

    @staticmethod
    def line(r):
        return f"#{r['id']} {r['date']} {'+' if r['kind'] == 'income' else ''}{r['amount']} {r['category']}: {r['note']}"

    def limits(self):
        return json.loads(self.budgets.read_text()) if self.budgets.exists() else {}

    def month(self, which):
        rows = [r for r in self.rows() if r["date"].startswith(which)]
        limits, totals = self.limits(), {}
        for r in rows:
            if r["kind"] == "spent":
                totals[r["category"]] = totals.get(r["category"], Decimal(0)) + Decimal(r["amount"])
        came = sum((Decimal(r["amount"]) for r in rows if r["kind"] == "income"), Decimal("0.00"))
        spent = sum(totals.values(), Decimal("0.00"))
        lines = [f"{which}: spent {spent}, received {came}, left {came - spent}"]
        for name in sorted(set(totals) | set(limits), key=lambda n: -totals.get(n, 0)):
            line = f"- {name}: {totals.get(name, Decimal('0.00'))}"
            if name in limits:
                left = Decimal(limits[name]) - totals.get(name, 0)
                line += f" of {limits[name]} ({f'{left} left' if left >= 0 else f'{-left} over'})"
            lines.append(line)
        return "\n".join(lines)

    def remove(self, number):
        rows = self.rows()
        gone = [r for r in rows if r["id"] == number.lstrip("#")]
        if not gone:
            stop(f"There is no entry {number}.")
        self.write([r for r in rows if r not in gone])
        return "Removed " + self.line(gone[0])

    def budget(self, category, amount):
        limits, value, category = self.limits(), money(amount), category.strip().lower()
        limits.pop(category, None)
        if value:
            limits[category] = str(value)
        self.folder.mkdir(parents=True, exist_ok=True)
        self.budgets.write_text(json.dumps(limits, indent=1))
        return f"Budget for {category}: {value or 'none'} a month"


def main(argv):
    if len(argv) < 2:
        stop(__doc__)
    diary, command, args = Diary(argv[0]), argv[1], argv[2:]
    this_month = date.today().isoformat()[:7]
    if command == "add" and len(args) in (3, 4):
        text = diary.add("spent", *args)
    elif command == "income" and len(args) in (2, 3):
        text = diary.add("income", args[0], "income", *args[1:])
    elif command == "month" and len(args) <= 1:
        text = diary.month(month(args[0]) if args else this_month)
    elif command == "list" and len(args) <= 1:
        which = month(args[0]) if args else this_month
        text = "\n".join(diary.line(r) for r in diary.rows() if r["date"].startswith(which)) or f"Nothing in {which}."
    elif command == "remove" and len(args) == 1:
        text = diary.remove(args[0])
    elif command == "budget" and len(args) == 2:
        text = diary.budget(*args)
    else:
        stop(__doc__)
    print(text)


if __name__ == "__main__":
    main(sys.argv[1:])
