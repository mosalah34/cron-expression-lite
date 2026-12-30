"""Five field cron expressions.

``CronSchedule("*/15 9-17 * * MON-FRI")`` parses an expression, ``matches`` tests
a moment, ``next_after`` and ``next_runs`` work out when it fires next, and
``describe`` shows the parsed fields for a log line.

Pure Python, no dependencies, no scheduler and no clock of its own: you pass the
moment in.
"""

from .schedule import CronError, CronSchedule

__all__ = ["CronError", "CronSchedule"]

__version__ = "0.1.0"
