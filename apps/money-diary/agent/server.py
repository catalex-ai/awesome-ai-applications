"""The diary as tools. Which person's diary it is comes from the chat, never from a message."""
import contextlib
import io

import money
from kit import clock, mcp, people  # noqa: F401  clock adds time_now
from kit.mcp import Refused, tool

for name in ("remind", "schedule_work", "scheduled", "unschedule", "act_for"):  # the diary never writes first
    mcp.TOOLS.pop(name, None)


def run(command, *args):
    said = io.StringIO()
    try:
        with contextlib.redirect_stdout(said):
            money.main([people.here(), command, *[str(a) for a in args if a != ""]])
    except SystemExit:
        raise Refused(said.getvalue().strip()) from None
    return said.getvalue().strip()


@tool
def add_spent(amount: str, category: str, note: str, day: str = "") -> str:
    """Save one thing this person spent. amount is a plain number such as 4.50. day is YYYY-MM-DD, or empty for today."""
    return run("add", amount, category, note or "-", day)


@tool
def add_income(amount: str, note: str, day: str = "") -> str:
    """Save money this person received."""
    return run("income", amount, note or "-", day)


@tool
def month(which: str = "") -> str:
    """Totals by category against the budgets, for YYYY-MM or this month."""
    return run("month", which)


@tool
def entries(which: str = "") -> str:
    """Every entry with its number, for YYYY-MM or this month."""
    return run("list", which)


@tool
def remove_entry(number: int) -> str:
    """Delete one entry by its number from entries."""
    return run("remove", number)


@tool
def set_budget(category: str, amount: str) -> str:
    """Set a monthly budget for a category. 0 removes it."""
    return run("budget", category, amount)


if __name__ == "__main__":
    mcp.serve("money")
