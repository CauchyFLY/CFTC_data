from __future__ import annotations

import argparse
import json
import logging
import time
from pathlib import Path
from typing import Any

from cftc_data.client import CFTCAPIError, CFTCClient
from cftc_data.config import DatasetSpec, load_app_config

logger = logging.getLogger(__name__)

DATASET_CONFIG: dict[str, dict[str, str]] = {
    "disaggregated_futures_only": {
        "dataset_id": "72hh-3qpy",
        "date_field": "report_date_as_yyyy_mm_dd",
        "description": "Disaggregated Commitments of Traders - Futures Only",
        "report_type": "FUTURES_ONLY",
    },
    "disaggregated_combined": {
        "dataset_id": "kh3c-gbw2",
        "date_field": "report_date_as_yyyy_mm_dd",
        "description": "Disaggregated Commitments of Traders - Combined",
        "report_type": "COMBINED",
    },
}


def _build_spec(dataset_name: str) -> DatasetSpec:
    if dataset_name not in DATASET_CONFIG:
        raise ValueError(
            f"Unknown dataset {dataset_name!r}. Available datasets: {', '.join(sorted(DATASET_CONFIG))}"
        )

    metadata = DATASET_CONFIG[dataset_name]
    return DatasetSpec(
        name=dataset_name,
        dataset_id=metadata["dataset_id"],
        date_field=metadata["date_field"],
        description=metadata["description"],
    )


def download_dataset(
    dataset_name: str,
    *,
    start_date: str | None = None,
    end_date: str | None = None,
    output_dir: str | Path = "data",
    save_raw_json: bool = False,
    retry_attempts: int = 3,
    retry_delay_seconds: float = 3.0,
) -> list[dict[str, Any]]:
    """Download one CFTC dataset, with retry and optional raw snapshot persistence."""
    if retry_attempts < 1:
        raise ValueError("retry_attempts must be >= 1")
    if retry_delay_seconds < 0:
        raise ValueError("retry_delay_seconds must be >= 0")

    config = load_app_config()
    spec = _build_spec(dataset_name)

    last_error: Exception | None = None
    for attempt in range(1, retry_attempts + 1):
        try:
            client = CFTCClient(
                base_url=config.api_base_url,
                app_token=config.app_token,
                page_size=config.page_size,
                timeout=config.request_timeout,
            )
            rows: list[dict[str, Any]] = []
            for page in client.iter_data(spec, start=start_date, end=end_date):
                rows.extend(page)
            break
        except (CFTCAPIError, OSError) as error:
            last_error = error
            if attempt == retry_attempts:
                raise RuntimeError(
                    f"Failed to download {dataset_name} after {retry_attempts} attempts"
                ) from error
            sleep_seconds = retry_delay_seconds * attempt
            logger.warning(
                "Download attempt %s/%s failed for %s: %s; retrying in %.1fs",
                attempt,
                retry_attempts,
                dataset_name,
                error,
                sleep_seconds,
            )
            time.sleep(sleep_seconds)
    else:
        if last_error is not None:
            raise RuntimeError(
                f"Failed to download {dataset_name} after {retry_attempts} attempts"
            ) from last_error
        raise RuntimeError(f"Failed to download {dataset_name}")

    if save_raw_json:
        raw_dir = Path(output_dir) / "raw"
        raw_dir.mkdir(parents=True, exist_ok=True)
        output_path = raw_dir / f"cftc_{dataset_name}.json"
        with output_path.open("w", encoding="utf-8") as handle:
            json.dump(rows, handle, ensure_ascii=False, indent=2)
        logger.info("Saved %s rows to %s", len(rows), output_path)
    else:
        logger.info("Downloaded %s rows for %s (raw snapshot disabled)", len(rows), dataset_name)

    return rows


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Download CFTC disaggregated COT rows with retries."
    )
    parser.add_argument(
        "--dataset",
        choices=sorted(DATASET_CONFIG),
        default="disaggregated_futures_only",
        help="Dataset name to download.",
    )
    parser.add_argument("--start-date", help="Inclusive start date, YYYY-MM-DD.")
    parser.add_argument("--end-date", help="Inclusive end date, YYYY-MM-DD.")
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=Path("data"),
        help="Destination root for raw JSON files when --save-raw-json is enabled.",
    )
    parser.add_argument(
        "--save-raw-json",
        action="store_true",
        help="Persist raw API rows to data/raw/cftc_{dataset}.json.",
    )
    parser.add_argument(
        "--retry-attempts",
        type=int,
        default=3,
        help="Retry attempts for dataset-level download failures.",
    )
    parser.add_argument(
        "--retry-delay-seconds",
        type=float,
        default=3.0,
        help="Base retry delay in seconds (multiplied by attempt count).",
    )
    return parser


def main() -> None:
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    args = build_parser().parse_args()
    if bool(args.start_date) != bool(args.end_date):
        raise ValueError("Provide both --start-date and --end-date, or neither")
    download_dataset(
        args.dataset,
        start_date=args.start_date,
        end_date=args.end_date,
        output_dir=args.output_dir,
        save_raw_json=args.save_raw_json,
        retry_attempts=args.retry_attempts,
        retry_delay_seconds=args.retry_delay_seconds,
    )


if __name__ == "__main__":
    main()
