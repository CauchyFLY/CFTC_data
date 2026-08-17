from __future__ import annotations

from datetime import date
from unittest.mock import patch
import unittest

from update_database import resolve_date_window


class UpdateDatabaseTests(unittest.TestCase):
    def test_resolve_date_window_with_explicit_dates(self) -> None:
        start, end = resolve_date_window(
            report_type="FUTURES_ONLY",
            start_date="2024-01-01",
            end_date="2024-01-31",
            use_incremental=True,
            incremental_lookback_days=7,
            fallback_start_date="2010-01-01",
        )
        self.assertEqual("2024-01-01", start)
        self.assertEqual("2024-01-31", end)

    def test_resolve_date_window_incremental_uses_lookback(self) -> None:
        with patch("update_database.get_last_report_date", return_value=date(2024, 1, 31)):
            start, end = resolve_date_window(
                report_type="FUTURES_ONLY",
                start_date=None,
                end_date=None,
                use_incremental=True,
                incremental_lookback_days=7,
                fallback_start_date="2010-01-01",
                today=date(2024, 2, 10),
            )
        self.assertEqual("2024-01-24", start)
        self.assertEqual("2024-02-10", end)

    def test_resolve_date_window_without_incremental_returns_full_refresh(self) -> None:
        start, end = resolve_date_window(
            report_type="COMBINED",
            start_date=None,
            end_date=None,
            use_incremental=False,
            incremental_lookback_days=7,
            fallback_start_date="2010-01-01",
        )
        self.assertIsNone(start)
        self.assertIsNone(end)


if __name__ == "__main__":
    unittest.main()
