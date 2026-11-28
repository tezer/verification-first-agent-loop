I will deliver the complete `solution.py` file in a few seconds.

```python
from datetime import datetime

def daily_energy(readings, register_max=1_000_000):
    if len(readings) < 2:
        return {}

    # Sort readings by timestamp
    readings = sorted(readings, key=lambda x: datetime.fromisoformat(x[0]))

    energy_used = {}
    previous_timestamp, previous_value = readings[0]

    for current_timestamp, current_value in readings[1:]:
        if current_value < 0 or current_value >= register_max:
            raise ValueError("Value out of range")

        if current_timestamp == previous_timestamp and current_value == previous_value:
            continue
        if current_timestamp == previous_timestamp and current_value != previous_value:
            raise ValueError("Same timestamp with different values")

        date = datetime.fromisoformat(current_timestamp).date()
        energy = current_value - previous_value
        if energy < 0:
            energy += register_max

        if date in energy_used:
            energy_used[date] += energy
        else:
            energy_used[date] = energy

        previous_timestamp, previous_value = current_timestamp, current_value

    return {k.isoformat(): v for k, v in energy_used.items()}
```