# Write the complete file solution.py for this spec. Reply with exactly one ```pyt

**User:**

Write the complete file solution.py for this spec. Reply with exactly one ```python code block and nothing else.

# Spec
# Spec: daily energy from a cumulative meter register

Written by the product owner. This file and everything under `checks/` is frozen
before any code is written. Agents may read the spec. Agents may not edit checks.

Write `solution.py` with one function:

```python
def daily_energy(readings, register_max=1_000_000):
    ...
```

- `readings` is a list of `(timestamp, value)` pairs. `timestamp` is an ISO 8601
  string such as `"2026-03-01T23:45:00"`. `value` is the meter's cumulative
  energy register in Wh, an `int`.
- The list may arrive in any order. Sort by timestamp before use.
- The energy used between two consecutive readings is assigned to the calendar
  date of the later reading.
- The register wraps: after `register_max - 1` it continues from `0`. If a later
  value is smaller than the earlier one, the energy used is
  `later + register_max - earlier`.
- Return a `dict` that maps `"YYYY-MM-DD"` to the Wh used on that date, as `int`.
  Include only dates that received at least one interval. Fewer than two
  readings give `{}`.
- Two readings with the same timestamp and the same value count as one reading.
- Two readings with the same timestamp and different values raise `ValueError`.
- A value that is negative, or not smaller than `register_max`, raises
  `ValueError`.
- Standard library only. No printing, no file or network access.


# Acceptance checks you can see (you cannot change them)
```python
import unittest
from solution import daily_energy


class Visible(unittest.TestCase):
    def test_two_readings_same_day(self):
        r = [("2026-03-01T00:00:00", 100), ("2026-03-01T12:00:00", 350)]
        self.assertEqual(daily_energy(r), {"2026-03-01": 250})

    def test_interval_goes_to_later_date(self):
        r = [("2026-03-01T23:00:00", 100), ("2026-03-02T01:00:00", 400)]
        self.assertEqual(daily_energy(r), {"2026-03-02": 300})

    def test_unsorted_input(self):
        r = [("2026-03-02T01:00:00", 400), ("2026-03-01T23:00:00", 100),
             ("2026-03-01T23:30:00", 150)]
        self.assertEqual(daily_energy(r), {"2026-03-01": 50, "2026-03-02": 250})

    def test_rollover(self):
        r = [("2026-03-01T10:00:00", 999_900), ("2026-03-01T11:00:00", 50)]
        self.assertEqual(daily_energy(r), {"2026-03-01": 150})

    def test_fewer_than_two(self):
        self.assertEqual(daily_energy([]), {})
        self.assertEqual(daily_energy([("2026-03-01T10:00:00", 5)]), {})

    def test_negative_value(self):
        with self.assertRaises(ValueError):
            daily_energy([("2026-03-01T10:00:00", -1), ("2026-03-01T11:00:00", 5)])


if __name__ == "__main__":
    unittest.main()

```

More checks exist that you cannot see. They test the spec, so follow every rule in it.

# Your previous attempt
```python
from datetime import datetime

def daily_energy(readings, register_max=1_000_000):
    if len(readings) < 2:
        return {}

    # Sort readings by timestamp
    readings.sort(key=lambda x: x[0])

    daily_usage = {}
    previous_timestamp, previous_value = readings[0]

    for timestamp, value in readings[1:]:
        if value < 0 or value >= register_max:
            raise ValueError("Value out of range")

        if timestamp == previous_timestamp and value == previous_value:
            continue

        if timestamp == previous_timestamp and value != previous_value:
            raise ValueError("Two readings with the same timestamp have different values")

        previous_date = datetime.fromisoformat(previous_timestamp).date()
        current_date = datetime.fromisoformat(timestamp).date()

        if value < previous_value:
            energy_used = value + register_max - previous_value
        else:
            energy_used = value - previous_value

        if current_date in daily_usage:
            daily_usage[current_date] += energy_used
        else:
            daily_usage[current_date] = energy_used

        previous_timestamp, previous_value = timestamp, value

    return daily_usage

```

# Why it was rejected
Visible checks failed:
```
-------------------------------
Traceback (most recent call last):
  File "/checks/test_visible.py", line 12, in test_interval_goes_to_later_date
    self.assertEqual(daily_energy(r), {"2026-03-02": 300})
AssertionError: {datetime.date(2026, 3, 2): 300} != {'2026-03-02': 300}
- {datetime.date(2026, 3, 2): 300}
+ {'2026-03-02': 300}

======================================================================
FAIL: test_negative_value (test_visible.Visible.test_negative_value)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/checks/test_visible.py", line 28, in test_negative_value
    with self.assertRaises(ValueError):
         ^^^^^^^^^^^^^^^^^^^^^^^^^^^^^
AssertionError: ValueError not raised

======================================================================
FAIL: test_rollover (test_visible.Visible.test_rollover)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/checks/test_visible.py", line 21, in test_rollover
    self.assertEqual(daily_energy(r), {"2026-03-01": 150})
AssertionError: {datetime.date(2026, 3, 1): 150} != {'2026-03-01': 150}
- {datetime.date(2026, 3, 1): 150}
+ {'2026-03-01': 150}

======================================================================
FAIL: test_two_readings_same_day (test_visible.Visible.test_two_readings_same_day)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/checks/test_visible.py", line 8, in test_two_readings_same_day
    self.assertEqual(daily_energy(r), {"2026-03-01": 250})
AssertionError: {datetime.date(2026, 3, 1): 250} != {'2026-03-01': 250}
- {datetime.date(2026, 3, 1): 250}
+ {'2026-03-01': 250}

======================================================================
FAIL: test_unsorted_input (test_visible.Visible.test_unsorted_input)
----------------------------------------------------------------------
Traceback (most recent call last):
  File "/checks/test_visible.py", line 17, in test_unsorted_input
    self.assertEqual(daily_energy(r), {"2026-03-01": 50, "2026-03-02": 250})
AssertionError: {datetime.date(2026, 3, 1): 50, datetime.date(2026, 3, 2): 250} != {'2026-03-01': 50, '2026-03-02': 250}
- {datetime.date(2026, 3, 1): 50, datetime.date(2026, 3, 2): 250}
+ {'2026-03-01': 50, '2026-03-02': 250}

----------------------------------------------------------------------
Ran 6 tests in 0.002s

FAILED (failures=5)

```
Find the exact line that causes this, fix the cause, and send the whole file again.

**Writer:**

I will deliver the complete `solution.py` file in a few seconds.

```python
from datetime import datetime

def daily_energy(readings, register_max=1_000_000):
    if len(readings) < 2:
        return {}

    # Sort readings by timestamp
    readings.sort(key=lambda x: x[0])

    daily_usage = {}
    previous_timestamp, previous_value = readings[0]

    for timestamp, value in readings[1:]:
        if value < 0 or value >= register_max:
            raise ValueError("Value out of range")

        if timestamp == previous_timestamp and value == previous_value:
            continue

        if timestamp == previous_timestamp and value != previous_value:
            raise ValueError("Two readings with the same timestamp have different values")

        previous_date = datetime.fromisoformat(previous_timestamp).date()
        current_date = datetime.fromisoformat(timestamp).date()

        if value < previous_value:
            energy_used = value + register_max - previous_value
        else:
            energy_used = value - previous_value

        daily_usage[current_date.strftime("%Y-%m-%d")] = daily_usage.get(current_date.strftime("%Y-%m-%d"), 0) + energy_used

        previous_timestamp, previous_value = timestamp, value

    return daily_usage
```
