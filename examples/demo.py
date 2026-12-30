"""Parse a few cron expressions and show when they fire.

Everything here uses fixed moments, so the output is the same on every run. The
times are plain local times with no timezone attached: cron has no idea about
daylight saving, and neither does this module.
"""

import os
import sys
from datetime import datetime

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from cron_lite import CronError, CronSchedule  # noqa: E402

SCHEDULES = [
    ("*/15 9-17 * * MON-FRI", datetime(2027, 1, 4, 8, 0), "every quarter hour, office hours, weekdays"),
    ("0 6 1 * *", datetime(2027, 1, 15, 12, 0), "six in the morning on the first of the month"),
    ("0 0 29 2 *", datetime(2026, 3, 1), "the leap day"),
    ("0 0 13 * FRI", datetime(2027, 1, 12), "the 13th, or any Friday"),
]


def main() -> None:
    for expression, start, note in SCHEDULES:
        schedule = CronSchedule(expression)
        print("%s" % expression)
        print("  %s" % note)
        print("  parsed: minute %s | hour %s | day %s | month %s | weekday %s"
              % (schedule.describe()["minute"], schedule.describe()["hour"],
                 schedule.describe()["day of month"], schedule.describe()["month"],
                 schedule.describe()["day of week"]))
        print("  from %s the next three are:" % start.strftime("%Y-%m-%d %H:%M"))
        for moment in schedule.next_runs(start, 3):
            print("    %s  (%s)" % (moment.strftime("%Y-%m-%d %H:%M"),
                                    moment.strftime("%A")))
        print()

    print("a malformed expression:")
    for broken in ("* * * *", "60 * * * *", "0 0 30 2 *"):
        try:
            schedule = CronSchedule(broken)
            schedule.next_after(datetime(2027, 1, 1))
        except CronError as exc:
            print("  %-12s %s" % (broken, exc))
        else:
            print("  %-12s accepted, which would be a bug" % broken)


if __name__ == "__main__":
    main()
