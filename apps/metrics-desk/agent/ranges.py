"""Time ranges in words, worked out here so nobody does date sums in their head.

A range is (first day, first day after it)."""
import re
from datetime import date, timedelta

from kit.mcp import Refused

WORDS = "today, yesterday, last 7 days, this week, last week, this month, last month, this quarter, last quarter, this year, last year"


def months(day, count):
    """The first of the month `count` months from day's month."""
    n = day.year * 12 + day.month - 1 + count
    return date(n // 12, n % 12 + 1, 1)


def starts(unit, today, back=0):
    if unit == "week":
        return today - timedelta(days=today.weekday() + 7 * back)
    if unit == "month":
        return months(today, -back)
    if unit == "quarter":
        return months(today, -((today.month - 1) % 3) - 3 * back)
    return date(today.year - back, 1, 1)


def between(period, today):
    text = re.sub(r"\s+", " ", period.lower().strip())
    tomorrow = today + timedelta(days=1)
    if text == "today":
        return today, tomorrow
    if text == "yesterday":
        return today - timedelta(days=1), today
    days = re.fullmatch(r"last (\d{1,4}) days", text)
    if days and int(days[1]):
        return today - timedelta(days=int(days[1])), today
    named = re.fullmatch(r"(this|last) (week|month|quarter|year)", text)
    if named:
        return (starts(named[2], today), tomorrow) if named[1] == "this" else (starts(named[2], today, 1), starts(named[2], today))
    exact = re.fullmatch(r"(\d{4}-\d\d-\d\d) to (\d{4}-\d\d-\d\d)", text)
    try:
        first, last = date.fromisoformat(exact[1]), date.fromisoformat(exact[2])
    except (TypeError, ValueError):
        raise Refused(f"I don't know the period {period!r}. Use one of: {WORDS}, or 2026-01-01 to 2026-01-31 with both days included.") from None
    if last < first:
        raise Refused("That period ends before it starts.")
    return first, last + timedelta(days=1)


def before(period, today):
    """The period to compare with: the same stretch of the one before."""
    first, end = between(period, today)
    named = re.fullmatch(r"(this|last) (week|month|quarter|year)", re.sub(r"\s+", " ", period.lower().strip()))
    if not named:
        return first - (end - first), first
    if named[1] == "last":
        return starts(named[2], first - timedelta(days=1)), first
    start = starts(named[2], today, 1)
    return start, min(start + (end - first), first)


def words(first, end):
    last = end - timedelta(days=1)
    if first == last:
        return f"{first.day} {first:%b %Y}"
    return f"{first.day} {first:%b}{'' if first.year == last.year else f' {first.year}'} to {last.day} {last:%b %Y}"
