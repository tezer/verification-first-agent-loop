"""Held back from the writer. Run by the loop only."""
import unittest
from solution import daily_energy


class Hidden(unittest.TestCase):
    def test_custom_register_max_rollover(self):
        r = [("2026-03-01T10:00:00", 990), ("2026-03-01T11:00:00", 10)]
        self.assertEqual(daily_energy(r, register_max=1000), {"2026-03-01": 20})

    def test_value_equal_to_register_max_rejected(self):
        with self.assertRaises(ValueError):
            daily_energy([("2026-03-01T10:00:00", 1000), ("2026-03-01T11:00:00", 5)],
                         register_max=1000)

    def test_duplicate_same_value_is_one_reading(self):
        r = [("2026-03-01T10:00:00", 100), ("2026-03-01T10:00:00", 100),
             ("2026-03-01T11:00:00", 160)]
        self.assertEqual(daily_energy(r), {"2026-03-01": 60})

    def test_duplicate_conflict_raises(self):
        with self.assertRaises(ValueError):
            daily_energy([("2026-03-01T10:00:00", 100), ("2026-03-01T10:00:00", 101),
                          ("2026-03-01T11:00:00", 160)])

    def test_three_days_and_int_values(self):
        r = [("2026-03-01T00:00:00", 0), ("2026-03-01T12:00:00", 10),
             ("2026-03-02T12:00:00", 40), ("2026-03-03T12:00:00", 100)]
        out = daily_energy(r)
        self.assertEqual(out, {"2026-03-01": 10, "2026-03-02": 30, "2026-03-03": 60})
        self.assertTrue(all(type(v) is int for v in out.values()))

    def test_zero_use_interval_is_kept(self):
        r = [("2026-03-01T10:00:00", 7), ("2026-03-01T11:00:00", 7)]
        self.assertEqual(daily_energy(r), {"2026-03-01": 0})

    def test_duplicate_pair_is_one_reading(self):
        r = [("2026-03-01T10:00:00", 5), ("2026-03-01T10:00:00", 5)]
        self.assertEqual(daily_energy(r), {})


if __name__ == "__main__":
    unittest.main()
