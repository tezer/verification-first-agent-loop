```json
{
  "audit": [
    {
      "rule": 1,
      "status": "ok",
      "evidence": "readings is a list of `(timestamp, value)` pairs. `timestamp` is an ISO 8601 string such as \"2026-03-01T23:45:00\". `value` is the meter's cumulative energy register in Wh, an `int`."
    },
    {
      "rule": 2,
      "status": "ok",
      "evidence": "ordered = sorted(seen.items(), key=lambda p: datetime.fromisoformat(p[0]))"
    },
    {
      "rule": 3,
      "status": "ok",
      "evidence": "day = datetime.fromisoformat(ts).date().isoformat()"
    },
    {
      "rule": 4,
      "status": "ok",
      "evidence": "if delta < 0:\n        delta += register_max"
    },
    {
      "rule": 5,
      "status": "ok",
      "evidence": "return out"
    },
    {
      "rule": 6,
      "status": "ok",
      "evidence": "seen = {} ... for ts, value in readings: seen[ts] = value"
    },
    {
      "rule": 7,
      "status": "broken",
      "evidence": ""
    },
    {
      "rule": 8,
      "status": "ok",
      "evidence": "if value < 0 or value >= register_max:\n            raise ValueError(\"value out of range\")"
    },
    {
      "rule": 9,
      "status": "ok",
      "evidence": "from datetime import datetime"
    }
  ]
}
```
I verified the code against the spec. Rule 7 is broken: the code does not raise `ValueError` if two readings have the same timestamp and different values.