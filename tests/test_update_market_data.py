from __future__ import annotations

import unittest

from cftc_data.config import DatasetSpec
from update_market_data import _select_specs, build_parser


class UpdateMarketDataTests(unittest.TestCase):
    def setUp(self) -> None:
        self.spec = DatasetSpec(
            name="sample",
            dataset_id="6dca-aqww",
            date_field="report_date_as_yyyy_mm_dd",
            description="Sample",
        )

    def test_select_specs_returns_named_dataset(self) -> None:
        self.assertEqual(
            [self.spec],
            _select_specs({"sample": self.spec}, "sample"),
        )

    def test_select_specs_rejects_unknown_dataset(self) -> None:
        with self.assertRaisesRegex(ValueError, "Available datasets: sample"):
            _select_specs({"sample": self.spec}, "missing")

    def test_parser_has_no_database_options(self) -> None:
        args = build_parser().parse_args([])

        self.assertFalse(hasattr(args, "init_db"))
        self.assertFalse(hasattr(args, "database"))


if __name__ == "__main__":
    unittest.main()

