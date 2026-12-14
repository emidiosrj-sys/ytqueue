import datetime as dt

from ytqueue.schedule import parse_offset, plan

TZ = parse_offset("-03:00")
START = dt.datetime(2026, 1, 5, 10, 0, tzinfo=TZ)


def test_parse_offset():
    assert parse_offset("-03:00").utcoffset(None) == dt.timedelta(hours=-3)
    assert parse_offset("+05:30").utcoffset(None) == dt.timedelta(hours=5, minutes=30)


def test_fills_remaining_slots_today_then_next_day():
    out = plan({"s": ["a", "b", "c"]}, {"s": ["18:00", "09:00"]}, START)
    assert [out[k].strftime("%d %H:%M") for k in "abc"] == ["05 18:00", "06 09:00", "06 18:00"]


def test_skips_taken_slots_even_in_another_timezone():
    taken = {dt.datetime(2026, 1, 5, 21, 0, tzinfo=dt.timezone.utc)}  # = 18:00 at -03:00
    out = plan({"s": ["a"]}, {"s": ["18:00"]}, START, taken)
    assert out["a"] == dt.datetime(2026, 1, 6, 18, 0, tzinfo=TZ)


def test_kinds_never_share_an_instant():
    out = plan({"x": ["a"], "y": ["b"]}, {"x": ["12:00"], "y": ["12:00"]}, START)
    assert out["a"] != out["b"]


def test_does_not_mutate_taken():
    taken = set()
    plan({"s": ["a"]}, {"s": ["12:00"]}, START, taken)
    assert taken == set()
