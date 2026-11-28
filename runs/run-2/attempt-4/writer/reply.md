I will deliver the complete `solution.py` file in a few seconds.

```python
from datetime import datetime

def daily_energy(readings, register_max=1_000_000):
    if len(readings) < 2:
        return {}

    # Sort readings by timestamp
    readings = sorted(readings, key=lambda x: x[0])

    energy_used = {}
    previous_timestamp, previous_value = readings[0]

    for timestamp, value in readings[1:]:
        if timestamp == previous_timestamp and value == previous_value:
            continue
        if timestamp == previous_timestamp and value != previous_value:
            raise ValueError("Two readings with the same timestamp and different values")
        if value < 0 or value >= register_max:
            raise ValueError("A value that is negative, or not smaller than register_max")

        date = datetime.fromisoformat(timestamp).date().strftime("%Y-%m-%d")

        if value < previous_value:
            energy_used[date] = value + register_max - previous_value
        else:
            energy_used[date] = value - previous_value

        previous_timestamp, previous_value = timestamp, value

    return energy_used
```