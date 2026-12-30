# cron-expression-lite

Parse five field cron expressions and work out when they fire next.

A device that wakes on a schedule, a log rotation that runs on the first of the
month, a job that runs every quarter hour during office hours: all of those are
one line of cron. This package reads that line, tells you whether a given minute
matches, and finds the next fire times, without a scheduler or a clock of its own.

Pure Python, no dependencies.

## The fields

```
minute  hour  day of month  month  day of week
```

Each field takes `*`, a number, a range `a-b`, a step `*/n` or `a-b/n`, and any of
those joined by commas. Months and weekdays also take three letter names (`JAN`,
`MON`). Days of the week run 0 to 7, where both 0 and 7 are Sunday.

As in the original cron, when both the day of month and the day of week are
restricted, a moment matches if *either* of them does. When only one is
restricted, that one decides alone.

## Use

```python
from datetime import datetime
from cron_lite import CronSchedule

schedule = CronSchedule("*/15 9-17 * * MON-FRI")

schedule.matches(datetime(2027, 1, 4, 9, 15))    # True
schedule.next_after(datetime(2027, 1, 4, 8, 0))  # 2027-01-04 09:00
schedule.next_runs(datetime(2027, 1, 4, 8, 0), 4)
schedule.describe()
# {'expression': '*/15 9-17 * * MON-FRI', 'minute': '0,15,30,45',
#  'hour': '9,10,11,...,17', 'day of month': '31 values, 1..31', ...}
```

A loop that keeps the next fire time and sleeps until it:

```python
now = datetime.now()
while True:
    now = schedule.next_after(now)
    sleep_until(now)
    run_the_job()
```

## API

| Call | Meaning |
| --- | --- |
| `CronSchedule(expression)` | Parse an expression. Raises `CronError` if it is malformed. |
| `matches(moment)` | Whether the expression fires at that exact minute. A moment with seconds or microseconds set is not a fire time. |
| `next_after(moment)` | The first fire time strictly after `moment`, rounded to the minute. |
| `next_runs(moment, count)` | The next `count` fire times, in order. |
| `describe()` | The parsed fields as strings, for a startup log line. |
| `CronError` | A malformed expression, a field out of range, a backwards range, or an expression that can never match. |

## Demo

`examples/demo.py` parses four expressions from fixed moments and prints the next
three fire times of each, then shows three malformed expressions being refused.
The moments are fixed, so the output is the same on every run.

```
python examples/demo.py
```

Output:

```
*/15 9-17 * * MON-FRI
  every quarter hour, office hours, weekdays
  parsed: minute 0,15,30,45 | hour 9,10,11,12,13,14,15,16,17 | day 31 values, 1..31 | month 1,2,3,4,5,6,7,8,9,10,11,12 | weekday 1,2,3,4,5
  from 2027-01-04 08:00 the next three are:
    2027-01-04 09:00  (Monday)
    2027-01-04 09:15  (Monday)
    2027-01-04 09:30  (Monday)

0 6 1 * *
  six in the morning on the first of the month
  parsed: minute 0 | hour 6 | day 1 | month 1,2,3,4,5,6,7,8,9,10,11,12 | weekday 0,1,2,3,4,5,6
  from 2027-01-15 12:00 the next three are:
    2027-02-01 06:00  (Monday)
    2027-03-01 06:00  (Monday)
    2027-04-01 06:00  (Thursday)

0 0 29 2 *
  the leap day
  parsed: minute 0 | hour 0 | day 29 | month 2 | weekday 0,1,2,3,4,5,6
  from 2026-03-01 00:00 the next three are:
    2028-02-29 00:00  (Tuesday)
    2032-02-29 00:00  (Sunday)
    2036-02-29 00:00  (Friday)

0 0 13 * FRI
  the 13th, or any Friday
  parsed: minute 0 | hour 0 | day 13 | month 1,2,3,4,5,6,7,8,9,10,11,12 | weekday 5
  from 2027-01-12 00:00 the next three are:
    2027-01-13 00:00  (Wednesday)
    2027-01-15 00:00  (Friday)
    2027-01-22 00:00  (Friday)

a malformed expression:
  * * * *      a cron expression has five fields (minute hour day month weekday), got 4 in '* * * *'
  60 * * * *   minute: 60 is outside 0..59
  0 0 30 2 *   no fire time within 2928 days of 2027-01-01T00:00:00; the expression can never match
```

The leap day schedule is the useful check here: from March 2026 it goes to 2028,
2032 and 2036, which is what the calendar actually does.

## Tests

```
python -m pytest
```

25 tests: field parsing (steps, ranges, lists, names, 7 as Sunday), the field
limits, malformed input, exact minute matching, seconds being refused, the
strictly-after rule, weekday-only schedules skipping the weekend, month and year
crossings, the leap day, the day-of-month-or-weekday rule, the count argument, and
an expression that can never match.

## Notes and limits

- Five fields only. No seconds field, no `@daily` shortcuts, no `L`, `W` or `#`
  forms.
- Times are naive `datetime` objects. Cron has no concept of daylight saving and
  neither does this module: hand it local time and check what happens across a
  clock change, where a fire time can be skipped or repeated.
- The search steps by month, day, hour and minute, which is fast enough for
  scheduling a next wake and is not built for scanning years of history.
- An expression that cannot ever match (the 30th of February) is reported after a
  bounded search rather than looping forever.
