"""Application and dataset configuration."""

from __future__ import annotations

import json
import os
import re
from dataclasses import dataclass
from pathlib import Path
from typing import Any

from dotenv import load_dotenv

PROJECT_ROOT = Path(__file__).resolve().parent.parent
PROJECTS_ROOT = PROJECT_ROOT.parent
DEFAULT_ENV_PATH = PROJECTS_ROOT / ".env"
DEFAULT_DATASETS_PATH = PROJECT_ROOT / "datasets.json"
DEFAULT_OUTPUT_DIR = PROJECT_ROOT / "data"

_DATASET_ID_PATTERN = re.compile(r"^[a-z0-9]{4}-[a-z0-9]{4}$")
_FIELD_PATTERN = re.compile(r"^[a-z][a-z0-9_]*$")


@dataclass(frozen=True)
class AppConfig:
    api_base_url: str
    app_token: str | None
    page_size: int
    request_timeout: float


@dataclass(frozen=True)
class DatasetSpec:
    name: str
    dataset_id: str
    date_field: str
    description: str


def load_app_config(env_file: Path | None = None) -> AppConfig:
    """Load CFTC API settings from the shared projects environment file."""
    load_dotenv(env_file or DEFAULT_ENV_PATH)

    page_size = int(os.getenv("CFTC_PAGE_SIZE", "10000"))
    if not 1 <= page_size <= 50000:
        raise ValueError("CFTC_PAGE_SIZE must be between 1 and 50000")

    request_timeout = float(os.getenv("CFTC_REQUEST_TIMEOUT", "30"))
    if request_timeout <= 0:
        raise ValueError("CFTC_REQUEST_TIMEOUT must be greater than zero")

    return AppConfig(
        api_base_url=os.getenv(
            "CFTC_API_BASE_URL",
            "https://publicreporting.cftc.gov/resource",
        ).rstrip("/"),
        app_token=os.getenv("CFTC_APP_TOKEN") or None,
        page_size=page_size,
        request_timeout=request_timeout,
    )


def load_dataset_specs(path: Path = DEFAULT_DATASETS_PATH) -> dict[str, DatasetSpec]:
    """Load and validate CFTC Socrata dataset definitions."""
    with path.open(encoding="utf-8") as file:
        raw_specs: dict[str, dict[str, Any]] = json.load(file)

    specs: dict[str, DatasetSpec] = {}
    for name, raw in raw_specs.items():
        dataset_id = str(raw.get("dataset_id", ""))
        date_field = str(raw.get("date_field", ""))
        description = str(raw.get("description", "")).strip()
        if not _DATASET_ID_PATTERN.fullmatch(dataset_id):
            raise ValueError(f"Dataset {name!r} has an invalid Socrata dataset_id")
        if not _FIELD_PATTERN.fullmatch(date_field):
            raise ValueError(f"Dataset {name!r} has an invalid date_field")
        if not description:
            raise ValueError(f"Dataset {name!r} requires a description")
        specs[name] = DatasetSpec(
            name=name,
            dataset_id=dataset_id,
            date_field=date_field,
            description=description,
        )
    return specs

