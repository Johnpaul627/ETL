# ============================================================
# CIGNALCARE+ ETL PIPELINE
# SOFTWARE QUALITY ASSURANCE - UNIT TESTING
# ============================================================
# Author: Loyd Kristian Descallar
#         JohnPaul Bello
#         John Mark Angelo Jebulan
#         Maricar Delos Santos
# Date: 2026-11-28
# Test Suite: Extraction
# Description: Unit tests for source retrieval, completeness,
# consistency, primary keys, and incremental extraction.
# ============================================================

import csv
import sys
import tempfile
import unittest

from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch

ROOT = Path(__file__).resolve().parents[1]

sys.path.insert(0, str(ROOT / "pipeline" / "extraction"))

import extract_incremental as extraction
import validate_extraction as validation


TABLE = "troubleshoot_outcomes"
CONFIG = extraction.TABLES[TABLE]
COLUMNS = CONFIG["columns"]

TIMESTAMP = datetime.fromisoformat("2026-11-28T10:00:00")


def valid_record(number=1):
    return {
        "id": f"00000000-0000-4000-8000-{number:012d}",
        "user_id": str(9000 + number),
        "location": "Balayan",
        "model_id": "model_1",
        "model_name": "Pace HD",
        "issue_id": "weak_signal",
        "issue_label": "Weak / Pixelated Signal",
        "outcome": "resolved",
        "created_at": TIMESTAMP.isoformat(),
        "session_id": f"SQA-{number}",
        "support_mode": "full",
        "is_final": "1",
        "video_watched": "0",
        "steps_completed": "4",
        "total_steps": "4",
        "last_step_id": "final"
    }


class ExtractionTests(unittest.TestCase):

    def setUp(self):
        self.temp = tempfile.TemporaryDirectory()
        self.folder = Path(self.temp.name)

        # Prevent actual PostgreSQL connections.
        self.connection_guard = patch(
            "psycopg.connect",
            side_effect=AssertionError(
                "Real database connections are prohibited."
            )
        )

        self.connection_guard.start()
        self.addCleanup(self.connection_guard.stop)
        self.addCleanup(self.temp.cleanup)

    def write_dataset(self, rows, columns=None):
        columns = columns or COLUMNS
        path = self.folder / "troubleshoot_outcomes.csv"

        with path.open(
            "w",
            newline="",
            encoding="utf-8-sig"
        ) as file:

            writer = csv.DictWriter(
                file,
                fieldnames=columns,
                extrasaction="ignore"
            )

            writer.writeheader()
            writer.writerows(rows)

        return path

    def validate_dataset(
        self,
        rows,
        source_count=None,
        columns=None
    ):

        path = self.write_dataset(rows, columns)

        if source_count is None:
            source_count = len(rows)

        last_id = valid_record()["id"]

        watermark = {
            "watermark": TIMESTAMP.isoformat(),
            "id": last_id
        }

        cursor = MagicMock()

        with patch.object(
            validation,
            "get_source_columns",
            return_value=COLUMNS
        ), patch.object(
            validation,
            "get_source_row_count",
            return_value=source_count
        ), patch.object(
            validation,
            "get_source_pk_profile",
            return_value={
                "null_ids": 0,
                "duplicate_ids": 0
            }
        ), patch.object(
            validation,
            "get_source_watermark",
            return_value=watermark
        ):

            return validation.validate_table(
                cursor,
                TABLE,
                CONFIG,
                {TABLE: str(path)},
                {TABLE: watermark}
            )

    # EX-01: Successful Data Retrieval

    def test_EX01_successful_data_retrieval(self):

        expected = valid_record()

        cursor = MagicMock()

        cursor.fetchall.return_value = [
            tuple(expected[c] for c in COLUMNS)
            + (TIMESTAMP,)
        ]

        state = {}

        with patch.object(
            extraction, "BASE_DIR", self.folder
        ), patch.object(
            extraction, "EXTRACT_DIR", self.folder
        ), patch.object(
            extraction, "append_log"
        ) as log:

            count, output = extraction.extract_table(
                cursor,
                TABLE,
                CONFIG,
                state,
                "SQA-EX01",
                full_refresh=True
            )

        self.assertEqual(count, 1)

        with output.open(
            encoding="utf-8-sig",
            newline=""
        ) as file:

            actual = list(csv.DictReader(file))

        self.assertEqual(actual, [expected])
        cursor.execute.assert_called_once()
        log.assert_called_once()

    # EX-02: Data Completeness Validation

    def test_EX02_missing_required_id(self):

        row = valid_record()
        row["id"] = ""

        result = self.validate_dataset([row])

        self.assertFalse(result["pk_null_pass"])
        self.assertFalse(result["completeness_pass"])
        self.assertEqual(result["status"], "FAIL")

    # EX-03: Data Consistency Validation

    def test_EX03_inconsistent_schema(self):

        columns = [
            column for column in COLUMNS
            if column != "created_at"
        ]

        result = self.validate_dataset(
            [valid_record()],
            columns=columns
        )

        self.assertFalse(result["columns_pass"])
        self.assertEqual(result["status"], "FAIL")

    # EX-04: Successful Extraction Validation

    def test_EX04_valid_complete_dataset(self):

        result = self.validate_dataset(
            [valid_record()]
        )

        self.assertTrue(result["columns_pass"])
        self.assertTrue(result["pk_null_pass"])
        self.assertTrue(result["pk_duplicate_pass"])
        self.assertTrue(result["watermark_pass"])
        self.assertTrue(result["completeness_pass"])
        self.assertEqual(result["status"], "PASS")

    # EX-05: Empty Source Data Validation

    def test_EX05_empty_required_dataset(self):

        cursor = MagicMock()
        cursor.fetchall.return_value = []

        with patch.object(
            extraction, "BASE_DIR", self.folder
        ), patch.object(
            extraction, "EXTRACT_DIR", self.folder
        ), patch.object(
            extraction, "append_log"
        ):

            count, output = extraction.extract_table(
                cursor,
                TABLE,
                CONFIG,
                {},
                "SQA-EX05",
                full_refresh=True
            )

        self.assertEqual(count, 0)

        profile = validation.read_csv_profile(output)
        self.assertEqual(profile["rows"], 0)

        # Full extraction expects one source record.
        result = self.validate_dataset(
            [],
            source_count=1
        )

        self.assertFalse(result["completeness_pass"])
        self.assertEqual(result["status"], "FAIL")

    # EX-06: Duplicate Primary Key

    def test_EX06_duplicate_primary_key(self):

        row = valid_record()

        result = self.validate_dataset(
            [row, dict(row)]
        )

        self.assertFalse(result["pk_duplicate_pass"])
        self.assertEqual(result["status"], "FAIL")

    # EX-07: Valid Empty Incremental Extraction

    def test_EX07_empty_incremental_extraction(self):

        cursor = MagicMock()
        cursor.fetchall.return_value = []

        state = {
            TABLE: {
                "watermark": TIMESTAMP.isoformat(),
                "id": valid_record()["id"]
            }
        }

        original_state = {
            TABLE: dict(state[TABLE])
        }

        with patch.object(
            extraction, "BASE_DIR", self.folder
        ), patch.object(
            extraction, "EXTRACT_DIR", self.folder
        ), patch.object(
            extraction, "append_log"
        ) as log:

            count, output = extraction.extract_table(
                cursor,
                TABLE,
                CONFIG,
                state,
                "SQA-EX07",
                full_refresh=False
            )

        self.assertEqual(count, 0)
        self.assertEqual(state, original_state)
        self.assertTrue(output.exists())
        self.assertEqual(log.call_args.args[0][9], "SUCCESS")

    # EX-08: Record Count Mismatch

    def test_EX08_record_count_mismatch(self):

        result = self.validate_dataset(
            [valid_record()],
            source_count=5
        )

        self.assertFalse(result["completeness_pass"])
        self.assertEqual(result["status"], "FAIL")


if __name__ == "__main__":
    unittest.main(verbosity=2)


