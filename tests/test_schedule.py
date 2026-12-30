from datetime import datetime

import pytest

from cron_lite import CronError, CronSchedule


def at(year, month, day, hour=0, minute=0, second=0):
    return datetime(year, month, day, hour, minute, second)


def test_an_expression_needs_five_fields():
    with pytest.raises(CronError):
        CronSchedule("* * * *")
    with pytest.raises(CronError):
        CronSchedule("* * * * * *")
    with pytest.raises(CronError):
        CronSchedule("")


def test_a_value_outside_its_field_is_refused():
    with pytest.raises(CronError):
        CronSchedule("60 * * * *")
    with pytest.raises(CronError):
        CronSchedule("* 24 * * *")
    with pytest.raises(CronError):
        CronSchedule("* * 0 * *")
    with pytest.raises(CronError):
        CronSchedule("* * * 13 *")
    with pytest.raises(CronError):
        CronSchedule("* * * * 8")


def test_a_backwards_range_is_refused():
    with pytest.raises(CronError):
        CronSchedule("30-10 * * * *")


def test_a_zero_step_is_refused():
    with pytest.raises(CronError):
        CronSchedule("*/0 * * * *")


def test_a_word_where_a_number_belongs_is_refused():
    with pytest.raises(CronError):
        CronSchedule("* * * * FUNDAY")


def test_steps_ranges_and_lists_are_read():
    schedule = CronSchedule("*/15 9-11 1,15 * *")
    assert sorted(schedule.minutes) == [0, 15, 30, 45]
    assert sorted(schedule.hours) == [9, 10, 11]
    assert sorted(schedule.days_of_month) == [1, 15]


def test_a_step_on_a_range():
    schedule = CronSchedule("0-30/10 * * * *")
    assert sorted(schedule.minutes) == [0, 10, 20, 30]


def test_month_and_weekday_names():
    schedule = CronSchedule("0 6 * JAN-MAR MON-FRI")
    assert sorted(schedule.months) == [1, 2, 3]
    assert sorted(schedule.days_of_week) == [1, 2, 3, 4, 5]


def test_seven_is_sunday_as_well_as_zero():
    assert CronSchedule("0 0 * * 7").days_of_week == {0}
    assert CronSchedule("0 0 * * SUN").days_of_week == {0}


def test_an_exact_minute_matches():
    schedule = CronSchedule("30 14 * * *")
    assert schedule.matches(at(2027, 5, 4, 14, 30)) is True
    assert schedule.matches(at(2027, 5, 4, 14, 31)) is False
    assert schedule.matches(at(2027, 5, 4, 13, 30)) is False


def test_a_moment_with_seconds_is_not_a_fire_time():
    schedule = CronSchedule("* * * * *")
    assert schedule.matches(at(2027, 5, 4, 14, 30, 1)) is False


def test_the_next_fire_is_strictly_after_the_moment_given():
    schedule = CronSchedule("* * * * *")
    assert schedule.next_after(at(2027, 5, 4, 14, 30)) == at(2027, 5, 4, 14, 31)


def test_seconds_and_microseconds_are_dropped_from_the_start():
    schedule = CronSchedule("0 * * * *")
    moment = datetime(2027, 5, 4, 14, 30, 45, 123456)
    assert schedule.next_after(moment) == at(2027, 5, 4, 15, 0)


def test_weekday_only_schedule_skips_the_weekend():
    schedule = CronSchedule("0 9 * * MON-FRI")
    friday = at(2027, 1, 8, 10, 0)          # a Friday
    assert schedule.next_after(friday) == at(2027, 1, 11, 9, 0)   # Monday


def test_the_next_runs_are_in_order():
    schedule = CronSchedule("*/15 9-17 * * MON-FRI")
    runs = schedule.next_runs(at(2027, 1, 4, 8, 0), 3)
    assert runs == [at(2027, 1, 4, 9, 0), at(2027, 1, 4, 9, 15), at(2027, 1, 4, 9, 30)]


def test_a_monthly_schedule_crosses_the_month():
    schedule = CronSchedule("0 0 1 * *")
    assert schedule.next_after(at(2027, 1, 15, 12, 0)) == at(2027, 2, 1)


def test_a_yearly_schedule_crosses_the_year():
    schedule = CronSchedule("0 0 1 1 *")
    assert schedule.next_after(at(2027, 6, 1)) == at(2028, 1, 1)


def test_the_leap_day_only_fires_in_a_leap_year():
    schedule = CronSchedule("0 0 29 2 *")
    assert schedule.next_after(at(2026, 3, 1)) == at(2028, 2, 29)


def test_a_day_that_never_exists_is_refused():
    with pytest.raises(CronError):
        CronSchedule("0 0 30 2 *").next_after(at(2026, 1, 1))


def test_restricted_day_of_month_and_weekday_either_match():
    # The 13th of any month, or any Friday: the original cron behaviour.
    schedule = CronSchedule("0 0 13 * FRI")
    assert schedule.matches(at(2027, 1, 13)) is True      # a Wednesday
    assert schedule.matches(at(2027, 1, 8)) is True       # a Friday
    assert schedule.matches(at(2027, 1, 12)) is False     # neither


def test_only_one_restricted_day_field_decides_alone():
    schedule = CronSchedule("0 0 * * FRI")
    assert schedule.matches(at(2027, 1, 13)) is False
    assert schedule.matches(at(2027, 1, 8)) is True


def test_a_count_of_zero_returns_nothing():
    assert CronSchedule("0 0 * * *").next_runs(at(2027, 1, 1), 0) == []


def test_a_negative_count_is_refused():
    with pytest.raises(CronError):
        CronSchedule("0 0 * * *").next_runs(at(2027, 1, 1), -1)


def test_describe_shows_the_parsed_fields():
    described = CronSchedule("*/15 9-17 * * MON-FRI").describe()
    assert described["minute"] == "0,15,30,45"
    assert described["day of week"] == "1,2,3,4,5"
    assert described["expression"] == "*/15 9-17 * * MON-FRI"


def test_the_expression_is_normalised():
    assert CronSchedule("  0   0  *  *  * ").expression == "0 0 * * *"
