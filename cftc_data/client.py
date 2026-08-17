"""HTTP client for CFTC Public Reporting Socrata datasets."""

from __future__ import annotations

from collections.abc import Iterator
from datetime import date
from typing import Any, Protocol

import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .config import DatasetSpec


class CFTCAPIError(RuntimeError):
    """Raised when the CFTC API returns an invalid or error response."""

    def __init__(self, message: str, *, status_code: int | None = None) -> None:
        super().__init__(message)
        self.status_code = status_code


class ResponseLike(Protocol):
    status_code: int

    def raise_for_status(self) -> None: ...

    def json(self) -> Any: ...


class SessionLike(Protocol):
    headers: Any

    def get(self, url: str, **kwargs: Any) -> ResponseLike: ...


class CFTCClient:
    def __init__(
        self,
        base_url: str,
        app_token: str | None = None,
        page_size: int = 10000,
        timeout: float = 30,
        session: SessionLike | None = None,
    ) -> None:
        self.base_url = base_url.rstrip("/")
        self.page_size = page_size
        self.timeout = timeout
        self.session = session or self._build_session()
        if app_token:
            self.session.headers["X-App-Token"] = app_token

    @staticmethod
    def _build_session() -> requests.Session:
        retry = Retry(
            total=5,
            backoff_factor=1,
            status_forcelist=(429, 500, 502, 503, 504),
            allowed_methods=frozenset({"GET"}),
            respect_retry_after_header=True,
        )
        session = requests.Session()
        session.mount("https://", HTTPAdapter(max_retries=retry))
        session.headers["User-Agent"] = "cftc-data-ingestor/1.0"
        return session

    def iter_data(
        self,
        spec: DatasetSpec,
        start: str | None = None,
        end: str | None = None,
    ) -> Iterator[list[dict[str, Any]]]:
        """Yield matching rows in stable, API-sized pages."""
        start_date = _parse_iso_date(start, "start") if start else None
        end_date = _parse_iso_date(end, "end") if end else None
        if start_date and end_date and start_date > end_date:
            raise ValueError("start date must not be after end date")

        offset = 0
        while True:
            response = self.session.get(
                f"{self.base_url}/{spec.dataset_id}.json",
                params=self._build_params(spec, start, end, offset),
                timeout=self.timeout,
            )
            try:
                response.raise_for_status()
            except requests.HTTPError as error:
                detail = ""
                body = getattr(response, "text", "")
                if isinstance(body, str) and body.strip():
                    detail = f" body={body.strip()[:200]}"
                raise CFTCAPIError(
                    f"CFTC API request failed with HTTP {response.status_code}{detail}",
                    status_code=response.status_code,
                ) from error
            try:
                payload = response.json()
            except requests.exceptions.JSONDecodeError as error:
                raise CFTCAPIError("CFTC API returned invalid JSON") from error

            if isinstance(payload, dict):
                message = payload.get("message") or payload.get("error") or payload
                raise CFTCAPIError(f"CFTC API error: {message}")
            if not isinstance(payload, list) or any(
                not isinstance(row, dict) for row in payload
            ):
                raise CFTCAPIError("CFTC API response must be a list of objects")

            rows: list[dict[str, Any]] = payload
            if rows:
                yield rows
            if len(rows) < self.page_size:
                break
            offset += len(rows)

    def _build_params(
        self,
        spec: DatasetSpec,
        start: str | None,
        end: str | None,
        offset: int,
    ) -> dict[str, str | int]:
        params: dict[str, str | int] = {
            "$limit": self.page_size,
            "$offset": offset,
            "$order": f"{spec.date_field} ASC, :id ASC",
        }
        conditions: list[str] = []
        if start:
            conditions.append(f"{spec.date_field} >= '{start}T00:00:00.000'")
        if end:
            conditions.append(f"{spec.date_field} <= '{end}T23:59:59.999'")
        if conditions:
            params["$where"] = " AND ".join(conditions)
        return params


def _parse_iso_date(value: str, label: str) -> date:
    try:
        return date.fromisoformat(value)
    except ValueError as error:
        raise ValueError(f"{label} date must use YYYY-MM-DD format") from error
