"""Atomic JSON Lines export for fetched CFTC records."""

from __future__ import annotations

import json
import os
import tempfile
from collections.abc import Iterable
from pathlib import Path
from typing import Any


def write_jsonl_atomic(
    pages: Iterable[list[dict[str, Any]]],
    destination: Path,
) -> int:
    """Write complete API results without leaving a partial destination file."""
    destination.parent.mkdir(parents=True, exist_ok=True)
    row_count = 0
    temp_path: Path | None = None
    try:
        with tempfile.NamedTemporaryFile(
            mode="w",
            encoding="utf-8",
            dir=destination.parent,
            prefix=f".{destination.name}.",
            suffix=".tmp",
            delete=False,
        ) as temp_file:
            temp_path = Path(temp_file.name)
            for page in pages:
                for row in page:
                    temp_file.write(
                        json.dumps(row, ensure_ascii=False, sort_keys=True) + "\n"
                    )
                    row_count += 1
            temp_file.flush()
            os.fsync(temp_file.fileno())
        os.replace(temp_path, destination)
        return row_count
    finally:
        if temp_path and temp_path.exists():
            temp_path.unlink()

