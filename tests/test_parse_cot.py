from __future__ import annotations

import unittest

from parse_cot import build_standard_row, rows_to_dataframe


class ParseCOTTests(unittest.TestCase):
    def test_build_standard_row_maps_common_cftc_fields(self) -> None:
        row = {
            "Report_Date_as_yyyy_mm_dd": "2024-01-31",
            "Market_and_Exchange_Names": "Chicago SRW Wheat",
            "CFTC_Contract_Market_Code": "ZW",
            "Commodity_Code": "001602",
            "Commodity_Name": "WHEAT",
            "Producer_Merchant_Positions_Long_All": "1200",
            "Producer_Merchant_Positions_Short_All": "900",
            "M_Money_Positions_Long_All": "1400",
            "M_Money_Positions_Short_All": "500",
            "Open_Interest_All": "2000",
        }

        result = build_standard_row(row, report_type="FUTURES_ONLY")

        self.assertEqual("2024-01-31", result["report_date"])
        self.assertEqual("Chicago SRW Wheat", result["market_name"])
        self.assertEqual("ZW", result["cftc_contract_market_code"])
        self.assertEqual(300, result["producer_net"])
        self.assertEqual(900, result["managed_money_net"])
        self.assertAlmostEqual(0.45, result["managed_money_net_pct_oi"])

    def test_rows_to_dataframe_keeps_calculated_metrics(self) -> None:
        rows = [
            {
                "Report_Date_as_yyyy_mm_dd": "2024-02-01",
                "Market_and_Exchange_Names": "Corn",
                "CFTC_Contract_Market_Code": "C",
                "Commodity_Code": "001601",
                "Commodity_Name": "CORN",
                "Gross_Top_4_Long_All": "25.5%",
                "Gross_Top_4_Short_All": "24.8%",
                "Open_Interest_All": "5000",
                "Producer_Merchant_Positions_Long_All": "1000",
                "Producer_Merchant_Positions_Short_All": "800",
                "M_Money_Positions_Long_All": "600",
                "M_Money_Positions_Short_All": "200",
            }
        ]

        dataframe = rows_to_dataframe(rows, report_type="COMBINED")

        self.assertEqual(1, len(dataframe))
        self.assertEqual(200, dataframe.iloc[0]["producer_net"])
        self.assertEqual(400, dataframe.iloc[0]["managed_money_net"])
        self.assertAlmostEqual(0.08, dataframe.iloc[0]["managed_money_net_pct_oi"])
        self.assertAlmostEqual(25.5, dataframe.iloc[0]["gross_top4_long_pct"])
        self.assertAlmostEqual(24.8, dataframe.iloc[0]["gross_top4_short_pct"])


if __name__ == "__main__":
    unittest.main()
