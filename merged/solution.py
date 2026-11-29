from datetime import datetime

def daily_energy(readings, register_max=1_000_000):
    # Sort readings by timestamp
    readings.sort(key=lambda x: datetime.fromisoformat(x[0]))
    readings = [r for i, r in enumerate(readings) if i == 0 or r != readings[i - 1]]
    if len(readings) < 2:
        return {}

    # Check for duplicate timestamps with different values
    for i in range(1, len(readings)):
        if readings[i][0] == readings[i - 1][0] and readings[i][1] != readings[i - 1][1]:
            raise ValueError("Two readings with the same timestamp and different values")

    # Check for invalid values
    for timestamp, value in readings:
        if value < 0 or value >= register_max:
            raise ValueError("A value that is negative, or not smaller than register_max")

    energy_used = {}
    for i in range(1, len(readings)):
        timestamp1, value1 = readings[i - 1]
        timestamp2, value2 = readings[i]

        date2 = datetime.fromisoformat(timestamp2).date()
        date2_str = date2.strftime("%Y-%m-%d")

        if value2 < value1:
            energy = value2 + register_max - value1
        else:
            energy = value2 - value1

        if date2_str in energy_used:
            energy_used[date2_str] += energy
        else:
            energy_used[date2_str] = energy

    return energy_used
