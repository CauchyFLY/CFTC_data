from __future__ import annotations

import unittest
from typing import Any

from cftc_data.client import CFTCAPIError, CFTCClient
from cftc_data.config import DatasetSpec


class FakeResponse:
    def __init__(self, payload: Any) -> None:
        self.payload = payload
        self.status_code = 200

    def raise_for_status(self) -> None:
        return None

    def json(self) -> Any:
        return self.payload


class FakeSession:
    def __init__(self, responses: list[FakeResponse]) -> None:
        self.responses = responses
        self.headers: dict[str, str] = {}
        self.calls: list[dict[str, Any]] = []

    def get(self, url: str, **kwargs: Any) -> FakeResponse:
        self.calls.append({"url": url, **kwargs})
        return self.responses.pop(0)


class CFTCClientTests(unittest.TestCase):
    def setUp(self) -> None:
        self.spec = DatasetSpec(
            name="legacy",
            dataset_id="6dca-aqww",
            date_field="report_date_as_yyyy_mm_dd",
            description="Legacy futures only",
        )

    def test_iter_data_paginates_with_stable_date_query(self) -> None:
        session = FakeSession(
            [
                FakeResponse([{"id": 1}, {"id": 2}]),
                FakeResponse([{"id": 3}]),
            ]
        )
        client = CFTCClient(
            base_url="https://example.test/resource",
            page_size=2,
            session=session,
        )

        pages = list(client.iter_data(self.spec, "2024-01-01", "2024-01-31"))

        self.assertEqual([[{"id": 1}, {"id": 2}], [{"id": 3}]], pages)
        self.assertEqual(0, session.calls[0]["params"]["$offset"])
        self.assertEqual(2, session.calls[1]["params"]["$offset"])
        self.assertEqual(
            "report_date_as_yyyy_mm_dd >= '2024-01-01T00:00:00.000' AND "
            "report_date_as_yyyy_mm_dd <= '2024-01-31T23:59:59.999'",
            session.calls[0]["params"]["$where"],
        )

    def test_app_token_is_sent_as_a_header(self) -> None:
        session = FakeSession([FakeResponse([])])

        CFTCClient(
            base_url="https://example.test/resource",
            app_token="test-token",
            session=session,
        )

        self.assertEqual("test-token", session.headers["X-App-Token"])

    def test_iter_data_rejects_api_error_objects(self) -> None:
        session = FakeSession([FakeResponse({"error": True, "message": "bad query"})])
        client = CFTCClient(
            base_url="https://example.test/resource",
            session=session,
        )

        with self.assertRaisesRegex(CFTCAPIError, "bad query"):
            list(client.iter_data(self.spec))

    def test_iter_data_rejects_invalid_date_range(self) -> None:
        client = CFTCClient(
            base_url="https://example.test/resource",
            session=FakeSession([]),
        )

        with self.assertRaisesRegex(ValueError, "must not be after"):
            list(client.iter_data(self.spec, "2024-02-01", "2024-01-01"))


if __name__ == "__main__":
    unittest.main()
