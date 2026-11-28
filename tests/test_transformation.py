# ============================================================
# CIGNALCARE+ ETL PIPELINE
# SOFTWARE QUALITY ASSURANCE - UNIT TESTING
# ============================================================
# Author: Loyd Kristian Descallar
#         JohnPaul Bello
#         John Mark Angelo Jebulan
#         Maricar Delos Santos
# Date: 2026-11-28
# Test Suite: Transformation
# Description: Unit tests for S-01 transformation,
# standardization, quarantine, uniqueness and reconciliation.
# ============================================================

import copy
import unittest

from unittest.mock import patch

from pipeline.transformation.transform_s01 import (
    REQUIRED_COLUMNS,
    TRANSFORMED_COLUMNS,
    normalize_model_name,
    canonical_model_id,
    build_model_mapping,
    transform_rows,
    validate_transformation
)

OUTPUT_COLUMNS = REQUIRED_COLUMNS + TRANSFORMED_COLUMNS


def valid_record(number=1, model_name="  Pace  HD "):
    return {
        "id": f"00000000-0000-4000-8000-{number:012d}",
        "user_id": str(9000 + number),
        "location": "Balayan",
        "model_id": f"model_{number}",
        "model_name": model_name,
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
        "last_step_id": "final"
    }


class TransformationTests(unittest.TestCase):

    def setUp(self):
        guard = patch(
            "psycopg.connect",
            side_effect=AssertionError(
                "Real database connections are prohibited."
            )
        )

        guard.start()
        self.addCleanup(guard.stop)

    def transform(self, rows):

        mapping = build_model_mapping(rows)

        return transform_rows(
            rows,
            mapping,
            "SQA-TRANSFORMATION"
        )

    # TR-01: Successful Data Transformation

    def test_TR01_successful_transformation(self):

        rows = [valid_record()]

        output, rejected, modified = self.transform(rows)

        self.assertEqual(len(output), 1)
        self.assertEqual(len(rejected), 0)
        self.assertEqual(modified, 1)

        self.assertEqual(
            output[0]["standardized_model_name"],
            "Pace HD"
        )

        self.assertEqual(
            output[0]["canonical_model_id"],
            "model_pace_hd"
        )

        self.assertEqual(
            validate_transformation(
                rows, output, rejected, OUTPUT_COLUMNS
            ),
            []
        )

    # TR-02: Missing Value Handling

    def test_TR02_missing_model_name(self):

        rows = [valid_record(model_name="")]

        output, rejected, modified = self.transform(rows)

        self.assertEqual(len(output), 0)
        self.assertEqual(len(rejected), 1)
        self.assertEqual(modified, 0)

        self.assertEqual(
            rejected[0]["rejection_rule"], "S-01"
        )

        self.assertIn(
            "blank",
            rejected[0]["rejection_reason"]
        )

    # TR-03: Source Data Type and Value Preservation

    def test_TR03_source_data_types_preserved(self):

        source = valid_record()

        output, rejected, _ = self.transform([source])

        self.assertEqual(len(rejected), 0)

        for field in [
            "user_id",
            "steps_completed",
            "total_steps",
            "created_at"
        ]:

            self.assertEqual(
                output[0][field], source[field]
            )

            self.assertIsInstance(
                output[0][field], str
            )

    # TR-04: Data Standardization

    def test_TR04_model_name_standardization(self):

        self.assertEqual(
            normalize_model_name("   Pace   HD   "),
            "Pace HD"
        )

        self.assertEqual(
            normalize_model_name("Ｐａｃｅ HD"),
            "Pace HD"
        )

        self.assertEqual(
            canonical_model_id("Pace HD"),
            "model_pace_hd"
        )

    # TR-05: Invalid Data Handling

    def test_TR05_invalid_model_name(self):

        rows = [valid_record(model_name="!!!")]

        output, rejected, modified = self.transform(rows)

        self.assertEqual(len(output), 0)
        self.assertEqual(len(rejected), 1)
        self.assertEqual(modified, 0)

        self.assertIn(
            "cannot produce",
            rejected[0]["rejection_reason"]
        )

    # TR-06: Duplicate Record Detection

    def test_TR06_duplicate_record_detection(self):

        row = valid_record()

        rows = [row, copy.deepcopy(row)]

        output, rejected, _ = self.transform(rows)

        errors = validate_transformation(
            rows,
            output,
            rejected,
            OUTPUT_COLUMNS
        )

        self.assertTrue(
            any("Duplicate output IDs" in error
                for error in errors)
        )

    # TR-07: Canonical ID Collision

    def test_TR07_canonical_id_collision(self):

        rows = [
            valid_record(1, "Pace HD"),
            valid_record(2, "Pace-HD")
        ]

        with self.assertRaisesRegex(
            ValueError,
            "Canonical ID collision"
        ):

            build_model_mapping(rows)

    # TR-08: Record Reconciliation

    def test_TR08_record_reconciliation(self):

        rows = [
            valid_record(1, "Pace HD"),
            valid_record(2, "Humax HD"),
            valid_record(3, "")
        ]

        output, rejected, modified = self.transform(rows)

        self.assertEqual(len(rows), 3)
        self.assertEqual(len(output), 2)
        self.assertEqual(len(rejected), 1)
        self.assertEqual(modified, 2)

        self.assertEqual(
            len(rows),
            len(output) + len(rejected)
        )

        self.assertEqual(
            validate_transformation(
                rows, output, rejected, OUTPUT_COLUMNS
            ),
            []
        )

    # TR-09: Deterministic Canonical ID

    def test_TR09_deterministic_canonical_id(self):

        rows = [
            valid_record(1, "Pace HD"),
            valid_record(2, "  Pace   HD ")
        ]

        output, rejected, _ = self.transform(rows)

        self.assertEqual(len(output), 2)
        self.assertEqual(len(rejected), 0)

        self.assertEqual(
            output[0]["canonical_model_id"],
            output[1]["canonical_model_id"]
        )

    # TR-10: Source Data Preservation

    def test_TR10_source_data_preservation(self):

        rows = [
            valid_record(1, "  Pace  HD "),
            valid_record(2, "Humax HD")
        ]

        original = copy.deepcopy(rows)

        output, rejected, _ = self.transform(rows)

        self.assertEqual(rows, original)
        self.assertEqual(len(rejected), 0)

        for source, transformed in zip(original, output):

            for column in REQUIRED_COLUMNS:

                self.assertEqual(
                    source[column],
                    transformed[column]
                )


if __name__ == "__main__":
    unittest.main(verbosity=2)
