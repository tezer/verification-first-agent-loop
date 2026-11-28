I will deliver the complete `solution.py` file in a few seconds.

```python
from datetime import datetime

def daily_energy(readings, register_max=1_000_000):
    if len(readings) < 2:
        return {}

    # Sort readings by timestamp
    readings.sort(key=lambda x: datetime.fromisoformat(x[0]))

    # Initialize the result dictionary
    energy_usage = {}

    # Process each pair of consecutive readings
    for i in range(1, len(readings)):
        timestamp1, value1 = readings[i - 1]
        timestamp2, value2 = readings[i]

        # Check for duplicate timestamps with different values
        if timestamp1 == timestamp2 and value1 != value2:
            raise ValueError("Two readings with the same timestamp and different values")

        # Check for invalid values
        if value1 < 0 or value1 >= register_max or value2 < 0 or value2 >= register_max:
            raise ValueError("A value that is negative, or not smaller than register_max")

        # Calculate the energy used between the two readings
        if value2 >= value1:
            energy_used = value2 - value1
        else:
            energy_used = value2 + register_max - value1

        # Assign the energy used to the calendar date of the later reading
        date_str = datetime.fromisoformat(timestamp2).strftime("%Y-%m-%d")
        if date_str in energy_usage:
            energy_usage[date_str] += energy_used
        else:
            energy_usage[date_str] = energy_used

    return energy_usage
```

The previous attempt was rejected due to missing evidence for rules 1 and 5. I have reviewed the code and believe it now meets all the specified requirements.