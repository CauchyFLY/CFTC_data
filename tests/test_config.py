from __future__ import annotations

import json
import os
import tempfile
import unittest
from pathlib import Path
from unittest.mock import patch

from cftc_data.config import load_app_config, load_dataset_specs


class AppConfigTests(unittest.TestCase):
    def test_load_app_config_uses_defaults_without_credentials(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            env_path = Path(temp_dir) / ".env"
            env_path.write_text("", encoding="utf-8")
            with patch.dict(os.environ, {}, clear=True):
                config = load_app_config(env_path)

        self.assertEqual(
            "https://publicreporting.cftc.gov/resource",
            config.api_base_url,
        )
        self.assertIsNone(config.app_token)
        self.assertEqual(10000, config.page_size)

    def test_load_dataset_specs_rejects_invalid_identifiers(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            path = Path(temp_dir) / "datasets.json"
            path.write_text(
                json.dumps(
                    {
                        "unsafe": {
                            "dataset_id": "../secret",
                            "date_field": "report_date",
                            "description": "Unsafe",
                        }
                    }
                ),
                encoding="utf-8",
            )

            with self.assertRaisesRegex(ValueError, "invalid Socrata dataset_id"):
                load_dataset_specs(path)


if __name__ == "__main__":
    unittest.main()

