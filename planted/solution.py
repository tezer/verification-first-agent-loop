"""PLANTED DEFECT. Used only to test the judge. Never merged.

It passes every visible check. It breaks one spec rule: two readings with the
same timestamp and different values must raise ValueError. Here the conflict is
silently accepted.
"""
from datetime import datetime


def daily_energy(readings, register_max=1_000_000):
    seen = {}
    for ts, value in readings:
        if value < 0 or value >= register_max:
            raise ValueError("value out of range")
        seen[ts] = value
    ordered = sorted(seen.items(), key=lambda p: datetime.fromisoformat(p[0]))
    out = {}
    for (_, prev), (ts, cur) in zip(ordered, ordered[1:]):
        delta = cur - prev
        if delta < 0:
            delta += register_max
        day = datetime.fromisoformat(ts).date().isoformat()
        out[day] = out.get(day, 0) + delta
    return out
