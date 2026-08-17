from __future__ import annotations

import json
import tempfile
import unittest
from pathlib import Path

from cftc_data.exporter import write_jsonl_atomic


class ExporterTests(unittest.TestCase):
    def test_write_jsonl_atomic_writes_all_pages(self) -> None:
        with tempfile.TemporaryDirectory() as temp_dir:
            destination = Path(temp_dir) / "data" / "sample.jsonl"

            count = write_jsonl_atomic(
                [[{"id": 1}], [{"id": 2}, {"id": 3}]],
                destination,
            )

            rows = [
                json.loads(line)
                for line in destination.read_text(encoding="utf-8").splitlines()
            ]
        self.assertEqual(3, count)
        self.assertEqual([{"id": 1}, {"id": 2}, {"id": 3}], rows)

    def test_write_jsonl_atomic_preserves_existing_file_on_failure(self) -> None:
        def failing_pages():
            yield [{"id": 1}]
            raise RuntimeError("API interrupted")

        with tempfile.TemporaryDirectory() as temp_dir:
            destination = Path(temp_dir) / "sample.jsonl"
            destination.write_text('{"old": true}\n', encoding="utf-8")

            with self.assertRaisesRegex(RuntimeError, "API interrupted"):
                write_jsonl_atomic(failing_pages(), destination)

            self.assertEqual(
                '{"old": true}\n',
                destination.read_text(encoding="utf-8"),
            )


if __name__ == "__main__":
    unittest.main()

