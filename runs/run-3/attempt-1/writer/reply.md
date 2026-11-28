I will deliver the complete `solution.py` file in a few seconds.

```python
from datetime import datetime

def daily_energy(readings, register_max=1_000_000):
    if len(readings) < 2:
        return {}

    # Sort readings by timestamp
    readings.sort(key=lambda x: datetime.fromisoformat(x[0]))

    energy_usage = {}

    for i in range(1, len(readings)):
        timestamp1, value1 = readings[i - 1]
        timestamp2, value2 = readings[i]

        if value1 < 0 or value1 >= register_max or value2 < 0 or value2 >= register_max:
            raise ValueError("Value must be non-negative and less than register_max")

        if value1 == value2:
            continue

        if value2 < value1:
            value2 += register_max

        if timestamp1 == timestamp2:
            if value1 != value2:
                raise ValueError("Two readings with the same timestamp must have the same value")
            continue

        date2 = datetime.fromisoformat(timestamp2).date()
        energy_used = value2 - value1

        if date2 in energy_usage:
            energy_usage[date2] += energy_used
        else:
            energy_usage[date2] = energy_used

    return {date.isoformat(): energy for date, energy in energy_usage.items()}
```