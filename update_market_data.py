"""Fetch configured CFTC datasets and export them as JSON Lines snapshots."""

from __future__ import annotations

import argparse
import logging
from pathlib import Path

from cftc_data.client import CFTCClient
from cftc_data.config import (
    DEFAULT_DATASETS_PATH,
    DEFAULT_OUTPUT_DIR,
    DatasetSpec,
    load_app_config,
    load_dataset_specs,
)
from cftc_data.exporter import write_jsonl_atomic


def update_datasets(
    dataset_name: str = "all",
    start_date: str | None = None,
    end_date: str | None = None,
    datasets_file: Path = DEFAULT_DATASETS_PATH,
    output_dir: Path = DEFAULT_OUTPUT_DIR,
) -> dict[str, int]:
    """Fetch selected datasets and return exported row counts."""
    config = load_app_config()
    specs = load_dataset_specs(datasets_file)
    selected_specs = _select_specs(specs, dataset_name)
    client = CFTCClient(
        base_url=config.api_base_url,
        app_token=config.app_token,
        page_size=config.page_size,
        timeout=config.request_timeout,
    )

    results: dict[str, int] = {}
    for spec in selected_specs:
        destination = output_dir / f"{spec.name}.jsonl"
        results[spec.name] = write_jsonl_atomic(
            client.iter_data(spec, start=start_date, end=end_date),
            destination,
        )
    return results


def _select_specs(
    specs: dict[str, DatasetSpec], dataset_name: str
) -> list[DatasetSpec]:
    if dataset_name == "all":
        return list(specs.values())
    if dataset_name not in specs:
        available = ", ".join(sorted(specs))
        raise ValueError(
            f"Unknown dataset {dataset_name!r}. Available datasets: {available}"
        )
    return [specs[dataset_name]]


def build_parser() -> argparse.ArgumentParser:
    parser = argparse.ArgumentParser(
        description="Fetch CFTC Public Reporting datasets to JSON Lines files."
    )
    parser.add_argument("--dataset", default="all", help="Dataset name or 'all'.")
    parser.add_argument("--start-date", help="Inclusive report date in YYYY-MM-DD.")
    parser.add_argument("--end-date", help="Inclusive report date in YYYY-MM-DD.")
    parser.add_argument(
        "--datasets-file",
        type=Path,
        default=DEFAULT_DATASETS_PATH,
        help="Path to dataset definitions JSON.",
    )
    parser.add_argument(
        "--output-dir",
        type=Path,
        default=DEFAULT_OUTPUT_DIR,
        help="Directory for JSON Lines snapshots.",
    )
    return parser


def main() -> None:
    args = build_parser().parse_args()
    logging.basicConfig(
        level=logging.INFO,
        format="%(asctime)s %(levelname)s %(name)s: %(message)s",
    )
    if bool(args.start_date) != bool(args.end_date):
        raise ValueError("Provide both --start-date and --end-date, or neither")

    results = update_datasets(
        dataset_name=args.dataset,
        start_date=args.start_date,
        end_date=args.end_date,
        datasets_file=args.datasets_file,
        output_dir=args.output_dir,
    )
    for name, row_count in results.items():
        print(f"dataset={name} rows_exported={row_count}")


if __name__ == "__main__":
    main()

