import unittest

import pandas as pd

from src.logic import (
    calculate_hhi,
    days_of_cover,
    import_concentration,
    inventory_position,
    stock_risk,
)


class RiskAndInventoryLogicTests(unittest.TestCase):
    def test_hhi_equal_two_country_split(self):
        self.assertEqual(calculate_hhi([50, 50]), 5000.0)

    def test_hhi_single_source(self):
        self.assertEqual(calculate_hhi([100]), 10000.0)

    def test_hhi_empty(self):
        self.assertEqual(calculate_hhi([]), 0.0)

    def test_import_concentration(self):
        df = pd.DataFrame({"country": ["India", "China"], "import_value_inr": [25, 75]})
        result = import_concentration(df)
        self.assertEqual(round(float(result.iloc[0].share_pct), 2), 75.0)
        self.assertEqual(float(result.hhi.iloc[0]), 6250.0)

    def test_inventory_position(self):
        self.assertEqual(inventory_position(100, 10, 5, 20), 105)

    def test_days_of_cover(self):
        self.assertEqual(days_of_cover(100, 5), 20.0)
        self.assertIsNone(days_of_cover(100, 0))

    def test_stock_risk(self):
        self.assertEqual(stock_risk(3, 10, 20), "High")
        self.assertEqual(stock_risk(30, 10, 20), "Low")
        self.assertEqual(stock_risk(30, 10, 0), "Critical")


if __name__ == "__main__":
    unittest.main()
