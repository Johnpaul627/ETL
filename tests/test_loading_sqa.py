# ============================================================
# CIGNALCARE+ ETL PIPELINE
# SOFTWARE QUALITY ASSURANCE - UNIT TESTING
# ============================================================
# Author: Loyd Kristian Descallar
#         JohnPaul Bello
#         John Mark Angelo Jebulan
#         Maricar Delos Santos
# Date: 2026-11-28
# Test Suite: Loading
# Description: Unit tests for data preparation, insertion,
# idempotency, database errors, rollback and reconciliation.
# ============================================================

import csv
import hashlib
import io
import json
import os
import tempfile
import unittest

from contextlib import ExitStack, redirect_stdout
from datetime import datetime
from functools import partial
from pathlib import Path
from types import SimpleNamespace
from unittest.mock import MagicMock, patch

import psycopg

from pipeline.loading import load_s01 as loader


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
        "created_at": "2026-11-28T10:00:00",
        "session_id": f"SQA-{number}",
        "support_mode": "full",
        "is_final": "1",
        "video_watched": "0",
        "steps_completed": "4",
        "total_steps": "4",
        "last_step_id": "final",
        "standardized_model_name": "Pace HD",
        "canonical_model_id": "model_pace_hd"
    }


def csv_bytes(records):

    output = io.StringIO()

    writer = csv.DictWriter(
        output,
        fieldnames=loader.COLS
    )

    writer.writeheader()
    writer.writerows(records)

    return output.getvalue().encode("utf-8")


def sha256(raw):

    return hashlib.sha256(raw).hexdigest()


class LoadingSQATests(unittest.TestCase):

    def setUp(self):

        self.stack = ExitStack()
        self.addCleanup(self.stack.close)

        self.folder = Path(
            self.stack.enter_context(
                tempfile.TemporaryDirectory()
            )
        )

        self.records = [
            valid_record(1),
            valid_record(2)
        ]

        self.raw = csv_bytes(self.records)
        self.digest = sha256(self.raw)

        self.real_validate = loader.validate

        self.rows = self.real_validate(
            self.raw,
            self.digest,
            2
        )

        self.input_file = self.folder / "synthetic.csv"
        self.input_file.write_bytes(self.raw)

        self.connection = MagicMock()
        self.cursor = MagicMock()

        self.connection.closed = False
        self.connection._pool = None

        self.connection.__enter__.return_value = (
            self.connection
        )

        # Use the driver's context-manager exit logic
        # with a mocked connection; no actual database.

        self.connection.__exit__.side_effect = (
            lambda *args: psycopg.Connection.__exit__(
                self.connection, *args
            )
        )

        self.connection.cursor.return_value \
            .__enter__.return_value = self.cursor

        self.cursor.fetchone.side_effect = [
            ("cignalcare_warehouse",),
            None
        ]

        self.cursor.fetchall.side_effect = [
            [],
            self.rows
        ]

        # All database connections are mocked.

        self.mock_connect = self.stack.enter_context(
            patch(
                "psycopg.connect",
                return_value=self.connection
            )
        )

        self.stack.enter_context(
            patch("dotenv.load_dotenv")
        )

        self.stack.enter_context(
            patch.dict(
                os.environ,
                {
                    "WAREHOUSE_DATABASE_URL":
                        "postgresql://mock/mock"
                }
            )
        )

        self.stack.enter_context(
            patch.object(loader, "ROOT", self.folder)
        )

        self.stack.enter_context(
            patch.object(loader, "INPUT", self.input_file)
        )

        self.stack.enter_context(
            patch.object(loader, "DIGEST", self.digest)
        )

        self.stack.enter_context(
            patch.object(
                loader,
                "EXPECTED",
                {"Pace HD": 2}
            )
        )

        self.stack.enter_context(
            patch.object(
                loader,
                "validate",
                partial(
                    self.real_validate,
                    digest=self.digest,
                    expected_count=2
                )
            )
        )

        self.stack.enter_context(
            patch.object(
                loader.shutil,
                "disk_usage",
                return_value=SimpleNamespace(
                    free=100 * 1024 * 1024
                )
            )
        )

    def execute_loader(self):

        with redirect_stdout(io.StringIO()):
            exit_code = loader.main()

        logs = list(
            (self.folder / "state" / "loading")
            .glob("*.json")
        )

        self.assertEqual(len(logs), 1)

        report = json.loads(
            logs[0].read_text(encoding="utf-8")
        )

        return exit_code, report

    # LD-01: Successful Data Preparation

    def test_LD01_data_preparation(self):

        rows = self.real_validate(
            self.raw,
            self.digest,
            2
        )

        self.assertEqual(len(rows), 2)
        self.assertEqual(len(rows[0]), 18)

        user_index = loader.COLS.index("user_id")
        date_index = loader.COLS.index("created_at")

        self.assertEqual(rows[0][user_index], 9001)

        self.assertIsInstance(
            rows[0][user_index], int
        )

        self.assertIsInstance(
            rows[0][date_index], datetime
        )

        self.mock_connect.assert_not_called()

    # LD-02: Existing Record Validation

    def test_LD02_existing_records_skipped(self):

        self.cursor.fetchone.side_effect = [
            ("cignalcare_warehouse",),
            (self.digest,)
        ]

        self.cursor.fetchall.side_effect = [
            self.rows
        ]

        code, report = self.execute_loader()

        self.assertEqual(code, 0)

        self.assertEqual(
            report["status"],
            "SKIPPED_ALREADY_LOADED"
        )

        self.assertEqual(
            report["records_inserted"], 0
        )

        self.assertEqual(
            report["records_already_loaded"], 2
        )

        self.cursor.executemany.assert_not_called()

    # LD-03: New Record Identification

    def test_LD03_new_records_identified(self):

        code, report = self.execute_loader()

        self.assertEqual(code, 0)
        self.assertEqual(report["records_inserted"], 2)

        self.cursor.executemany.assert_called_once()

        actual_rows = (
            self.cursor.executemany.call_args.args[1]
        )

        expected_rows = [
            row + (loader.BATCH,)
            for row in self.rows
        ]

        self.assertEqual(actual_rows, expected_rows)

    # LD-04: Database Connection Failure

    def test_LD04_database_connection_failure(self):

        self.mock_connect.side_effect = (
            psycopg.OperationalError(
                "Simulated database connection failure"
            )
        )

        code, report = self.execute_loader()

        self.assertNotEqual(code, 0)
        self.assertEqual(report["status"], "FAILED")
        self.assertEqual(report["records_inserted"], 0)

        self.assertEqual(
            report["error_code"],
            "OperationalError"
        )

        self.cursor.executemany.assert_not_called()

    # LD-05: Data Integrity Validation

    def test_LD05_invalid_data_integrity(self):

        duplicate = valid_record()

        raw = csv_bytes([
            duplicate,
            dict(duplicate)
        ])

        with self.assertRaisesRegex(
            ValueError,
            "Duplicate ID"
        ):

            self.real_validate(
                raw, sha256(raw), 2
            )

        missing = valid_record()
        missing["id"] = ""

        raw = csv_bytes([missing])

        with self.assertRaisesRegex(
            ValueError,
            "Missing required value"
        ):

            self.real_validate(
                raw, sha256(raw), 1
            )

        self.mock_connect.assert_not_called()

    # LD-06: Successful Loading Validation

    def test_LD06_valid_loading_dataset(self):

        rows = self.real_validate(
            self.raw,
            self.digest,
            2
        )

        self.assertEqual(len(rows), 2)

        ids = [
            row[loader.COLS.index("id")]
            for row in rows
        ]

        self.assertEqual(
            len(ids),
            len(set(ids))
        )

        self.mock_connect.assert_not_called()

    # LD-07: Loading Failure and Rollback

    def test_LD07_insertion_failure_rollback(self):

        self.cursor.executemany.side_effect = (
            psycopg.errors.CheckViolation(
                "Simulated constraint violation"
            )
        )

        code, report = self.execute_loader()

        self.assertNotEqual(code, 0)
        self.assertEqual(report["status"], "FAILED")
        self.assertEqual(report["records_inserted"], 0)
        self.assertEqual(report["records_rejected"], 2)

        self.connection.rollback.assert_called_once()
        self.connection.commit.assert_not_called()

    # LD-08: Successful Mocked Database Insertion

    def test_LD08_successful_database_insertion(self):

        code, report = self.execute_loader()

        self.assertEqual(code, 0)
        self.assertEqual(report["status"], "SUCCESS")
        self.assertEqual(report["records_received"], 2)
        self.assertEqual(report["records_inserted"], 2)
        self.assertEqual(report["records_rejected"], 0)

        self.assertEqual(
            report["pre_load_result"], "PASS"
        )

        self.assertEqual(
            report["post_load_result"], "PASS"
        )

        self.mock_connect.assert_called_once()
        self.cursor.executemany.assert_called_once()
        self.connection.commit.assert_called_once()
        self.connection.rollback.assert_not_called()

    # LD-09: Post-Load Reconciliation Failure

    def test_LD09_reconciliation_failure(self):

        self.cursor.fetchall.side_effect = [
            [],
            self.rows[:1]
        ]

        code, report = self.execute_loader()

        self.assertNotEqual(code, 0)
        self.assertEqual(report["status"], "FAILED")

        self.assertEqual(
            report["post_load_result"], "FAIL"
        )

        self.connection.rollback.assert_called_once()
        self.connection.commit.assert_not_called()

    # LD-10: Unlogged Existing Batch

    def test_LD10_unlogged_existing_batch(self):

        self.cursor.fetchall.side_effect = [
            self.rows[:1]
        ]

        code, report = self.execute_loader()

        self.assertNotEqual(code, 0)
        self.assertEqual(report["status"], "FAILED")

        self.assertIn(
            "Unlogged batch rows exist",
            report["error_message"]
        )

        self.cursor.executemany.assert_not_called()
        self.connection.rollback.assert_called_once()


if __name__ == "__main__":
    unittest.main(verbosity=2)
