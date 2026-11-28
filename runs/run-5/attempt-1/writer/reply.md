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

        if current_date in daily_usage:
            daily_usage[current_date] += energy_used
        else:
            daily_usage[current_date] = energy_used

        previous_timestamp, previous_value = timestamp, value

    return daily_usage
```