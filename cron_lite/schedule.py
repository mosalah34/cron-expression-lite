"""Five field cron expressions: parse them, test a moment, find the next fire.

The fields are the usual five, in this order:

    minute  hour  day of month  month  day of week

Each field takes ``*``, a number, a range ``a-b``, a step ``*/n`` or ``a-b/n``,
and any of those joined by commas. Months and weekdays also take three letter
names (``JAN``, ``MON``). Days of the week run 0 to 7, where both 0 and 7 are
Sunday.

As in the original cron, if both the day of month and the day of week are
restricted, a moment matches when *either* of them does. If only one is
restricted, that one decides.

Times are plain ``datetime`` objects with no timezone attached. A cron expression
has no idea about daylight saving, so neither does this module: hand it local time
and check the result across a clock change.
"""

from __future__ import annotations

import calendar
from datetime import datetime, timedelta
from typing import Dict, Iterable, List, Sequence, Set

MINUTE = (0, 59)
HOUR = (0, 23)
DAY_OF_MONTH = (1, 31)
MONTH = (1, 12)
DAY_OF_WEEK = (0, 7)

MONTH_NAMES = {name.upper(): index for index, name in enumerate(calendar.month_abbr) if name}
DAY_NAMES = {"MON": 1, "TUE": 2, "WED": 3, "THU": 4, "FRI": 5, "SAT": 6, "SUN": 0}

FIELD_NAMES = ("minute", "hour", "day of month", "month", "day of week")
FIELD_LIMITS = (MINUTE, HOUR, DAY_OF_MONTH, MONTH, DAY_OF_WEEK)

# A search this long means the expression can never fire, which is what
# "0 0 30 2 *" (the 30th of February) looks like from the outside.
MAX_SEARCH_DAYS = 366 * 8


class CronError(ValueError):
    """Raised for a malformed expression or a moment that never matches."""


def _resolve(token: str, limits: Sequence[int], names: Dict[str, int], field: str) -> int:
    text = token.strip().upper()
    if names and text in names:
        return names[text]
    try:
        value = int(text)
    except ValueError:
        raise CronError("%s: %r is not a number or a known name" % (field, token))
    low, high = limits
    if not low <= value <= high:
        raise CronError("%s: %d is outside %d..%d" % (field, value, low, high))
    return value


def _parse_field(text: str, limits: Sequence[int], names: Dict[str, int], field: str) -> Set[int]:
    if not text:
        raise CronError("%s: field is empty" % (field,))
    low, high = limits
    values: Set[int] = set()
    for part in text.split(","):
        piece = part.strip()
        if not piece:
            raise CronError("%s: empty item in %r" % (field, text))
        step = 1
        if "/" in piece:
            piece, _, step_text = piece.partition("/")
            try:
                step = int(step_text)
            except ValueError:
                raise CronError("%s: step %r is not a number" % (field, step_text))
            if step < 1:
                raise CronError("%s: step must be at least 1" % (field,))
            piece = piece.strip()
        if piece == "*":
            start, end = low, high
        elif "-" in piece.lstrip("-"):
            first, _, last = piece.partition("-")
            start = _resolve(first, limits, names, field)
            end = _resolve(last, limits, names, field)
            if end < start:
                raise CronError("%s: range %r runs backwards" % (field, piece))
        else:
            start = _resolve(piece, limits, names, field)
            end = start
        values.update(range(start, end + 1, step))
    if not values:
        raise CronError("%s: %r selects nothing" % (field, text))
    return values


class CronSchedule:
    """One parsed cron expression."""

    def __init__(self, expression: str) -> None:
        if not isinstance(expression, str) or not expression.strip():
            raise CronError("a cron expression needs five fields")
        parts = expression.split()
        if len(parts) != 5:
            raise CronError(
                "a cron expression has five fields (minute hour day month weekday), got %d in %r"
                % (len(parts), expression)
            )
        self.expression = " ".join(parts)
        self.minutes = _parse_field(parts[0], MINUTE, {}, "minute")
        self.hours = _parse_field(parts[1], HOUR, {}, "hour")
        self.days_of_month = _parse_field(parts[2], DAY_OF_MONTH, {}, "day of month")
        self.months = _parse_field(parts[3], MONTH, MONTH_NAMES, "month")
        days = _parse_field(parts[4], DAY_OF_WEEK, DAY_NAMES, "day of week")
        self.days_of_week = {0 if day == 7 else day for day in days}
        self._day_of_month_restricted = parts[2].strip() != "*"
        self._day_of_week_restricted = parts[4].strip() != "*"

    # -- matching ----------------------------------------------------------

    def _day_matches(self, moment: datetime) -> bool:
        by_month_day = moment.day in self.days_of_month
        by_week_day = (moment.weekday() + 1) % 7 in self.days_of_week
        if self._day_of_month_restricted and self._day_of_week_restricted:
            return by_month_day or by_week_day
        if self._day_of_month_restricted:
            return by_month_day
        if self._day_of_week_restricted:
            return by_week_day
        return True

    def matches(self, moment: datetime) -> bool:
        """Whether the expression fires at this exact minute."""
        if moment.second != 0 or moment.microsecond != 0:
            return False
        return (
            moment.minute in self.minutes
            and moment.hour in self.hours
            and moment.month in self.months
            and self._day_matches(moment)
        )

    # -- searching ---------------------------------------------------------

    def next_after(self, moment: datetime) -> datetime:
        """The first fire strictly after ``moment``, to the minute."""
        start = (moment + timedelta(minutes=1)).replace(second=0, microsecond=0)
        limit = start + timedelta(days=MAX_SEARCH_DAYS)
        candidate = start
        while candidate < limit:
            if candidate.month not in self.months:
                candidate = _start_of_next_month(candidate)
                continue
            if not self._day_matches(candidate):
                candidate = (candidate + timedelta(days=1)).replace(hour=0, minute=0)
                continue
            if candidate.hour not in self.hours:
                candidate = (candidate + timedelta(hours=1)).replace(minute=0)
                continue
            if candidate.minute not in self.minutes:
                candidate += timedelta(minutes=1)
                continue
            return candidate
        raise CronError(
            "no fire time within %d days of %s; the expression can never match"
            % (MAX_SEARCH_DAYS, moment.isoformat())
        )

    def next_runs(self, moment: datetime, count: int) -> List[datetime]:
        """The next ``count`` fire times after ``moment``."""
        if count < 0:
            raise CronError("count must not be negative")
        runs: List[datetime] = []
        current = moment
        for _ in range(count):
            current = self.next_after(current)
            runs.append(current)
        return runs

    def describe(self) -> Dict[str, str]:
        """The parsed fields, for logging a schedule at startup."""
        return {
            "expression": self.expression,
            "minute": _describe_set(self.minutes),
            "hour": _describe_set(self.hours),
            "day of month": _describe_set(self.days_of_month),
            "month": _describe_set(self.months),
            "day of week": _describe_set(self.days_of_week),
        }

    def __repr__(self) -> str:
        return "CronSchedule(%r)" % (self.expression,)


def _describe_set(values: Iterable[int]) -> str:
    items = sorted(values)
    if not items:
        return "-"
    if len(items) > 12:
        return "%d values, %d..%d" % (len(items), items[0], items[-1])
    return ",".join(str(item) for item in items)


def _start_of_next_month(moment: datetime) -> datetime:
    if moment.month == 12:
        return datetime(moment.year + 1, 1, 1)
    return datetime(moment.year, moment.month + 1, 1)
