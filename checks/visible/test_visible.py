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
