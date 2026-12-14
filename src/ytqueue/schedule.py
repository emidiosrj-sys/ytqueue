"""Fills each queued video with the next free publish slot of its kind, day after day."""
import datetime as dt
from collections.abc import Iterable, Iterator


def parse_offset(offset: str) -> dt.timezone:
    """'-03:00' -> UTC-3."""
    sign = -1 if offset.startswith("-") else 1
    h, m = offset.lstrip("+-").split(":")
    return dt.timezone(sign * dt.timedelta(hours=int(h), minutes=int(m)))


def free_slots(times: list[str], start: dt.datetime, taken: set[dt.datetime]) -> Iterator[dt.datetime]:
    """Yield, in order, every daily slot at or after `start` that is not in `taken` (checked lazily)."""
    day = start.date()
    while True:
        for h in sorted(times):
            t = dt.datetime.combine(day, dt.time.fromisoformat(h), start.tzinfo)
            if t >= start and t not in taken:
                yield t
        day += dt.timedelta(days=1)


def plan(pending: dict[str, list[str]], slots: dict[str, list[str]], start: dt.datetime,
         taken: Iterable[dt.datetime] = ()) -> dict[str, dt.datetime]:
    """Map each pending item to a slot. Two videos never share the same instant, even across kinds."""
    used, out = set(taken), {}
    for kind, items in pending.items():
        free = free_slots(slots[kind], start, used)
        for item in items:
            out[item] = next(free)
            used.add(out[item])
    return out
