
# ============================================================
# CIGNALCARE+ ETL PIPELINE
# SOFTWARE QUALITY ASSURANCE - FINAL PROJECT
# ============================================================
# Author: Loyd Kristian Descallar
#         JohnPaul Bello
#         John Mark Angelo Jebulan
#         Maricar Delos Santos
# Date: 2026-11-28
# Description: Successful and failed ETL demonstrations.
# ============================================================

import argparse
import csv
import json
import os
import sys

from collections import Counter
from datetime import datetime
from pathlib import Path
from unittest.mock import MagicMock, patch
from uuid import uuid4

import psycopg

ROOT = Path(__file__).resolve().parent

sys.path.insert(
    0, str(ROOT / "pipeline" / "extraction")
)

import extract_incremental as extraction
import validate_extraction as validation

from pipeline.transformation import transform_s01 as transform
from pipeline.loading import load_s01 as loader


TABLE = "troubleshoot_outcomes"
CONFIG = extraction.TABLES[TABLE]
COLUMNS = CONFIG["columns"]

TARGET = "cignalcare_warehouse_sqa"

EXPECTED_MODELS = {
    "Pace HD": 2,
    "Humax HD": 2,
    "GIEC HD": 2
}


def separator():
    print("=" * 65)


def extract_synthetic(source, folder, batch):

    with source.open(
        encoding="utf-8-sig",
        newline=""
    ) as file:

        reader = csv.DictReader(file)
        columns = reader.fieldnames
        rows = list(reader)

    if columns != COLUMNS:
        raise ValueError("Source schema mismatch")

    if len(rows) != 6:
        raise ValueError("Expected exactly 6 synthetic records")

    if any(
        None in row or
        any(value is None for value in row.values())
        for row in rows
    ):
        raise ValueError("Invalid CSV row width")

    rows.sort(
        key=lambda row: (
            datetime.fromisoformat(row["created_at"]),
            row["id"]
        )
    )

    cursor = MagicMock()

    cursor.fetchall.return_value = [
        tuple(row[c] for c in COLUMNS)
        + (datetime.fromisoformat(row["created_at"]),)
        for row in rows
    ]

    state = {}

    with patch.object(
        extraction, "EXTRACT_DIR", folder
    ), patch.object(
        extraction, "append_log"
    ) as audit:

        count, output = extraction.extract_table(
            cursor,
            TABLE,
            CONFIG,
            state,
            batch,
            full_refresh=True
        )

    cursor.execute.assert_called_once()
    audit.assert_called_once()

    (folder / "extraction-log.json").write_text(
        json.dumps(audit.call_args.args[0], indent=2),
        encoding="utf-8"
    )

    ids = [row["id"] for row in rows]

    pk = {
        "null_ids": sum(not value for value in ids),
        "duplicate_ids": sum(
            n - 1
            for value, n in Counter(ids).items()
            if value and n > 1
        )
    }

    watermark = {
        "watermark": datetime.fromisoformat(
            rows[-1]["created_at"]
        ).isoformat(),
        "id": rows[-1]["id"]
    }

    with patch.object(
        validation,
        "get_source_columns",
        return_value=COLUMNS
    ), patch.object(
        validation,
        "get_source_row_count",
        return_value=len(rows)
    ), patch.object(
        validation,
        "get_source_pk_profile",
        return_value=pk
    ), patch.object(
        validation,
        "get_source_watermark",
        return_value=watermark
    ):

        result = validation.validate_table(
            MagicMock(),
            TABLE,
            CONFIG,
            {TABLE: str(output)},
            state
        )

    (folder / "extraction-validation.json").write_text(
        json.dumps(result, indent=2),
        encoding="utf-8"
    )

    if count != 6 or result["status"] != "PASS":
        raise ValueError(
            "Extraction validation failed: "
            + "; ".join(result["notes"])
        )

    return output


def show_database(batch):

    dsn = os.environ.get(
        "WAREHOUSE_DEMO_DATABASE_URL"
    )

    if not dsn:
        raise ValueError(
            "WAREHOUSE_DEMO_DATABASE_URL is not configured"
        )

    with psycopg.connect(
        dsn, connect_timeout=10
    ) as conn:

        with conn.cursor() as cur:

            cur.execute("SELECT current_database()")

            if cur.fetchone()[0] != TARGET:
                raise ValueError(
                    "Refusing to access a non-demo database"
                )

            cur.execute(
                """
                SELECT model_name,
                       standardized_model_name,
                       canonical_model_id
                FROM warehouse.troubleshoot_outcomes
                WHERE batch_id = %s
                ORDER BY id
                """,
                (batch,)
            )

            records = cur.fetchall()

    print()
    separator()
    print("POSTGRESQL DATABASE:", TARGET)
    print("BATCH:", batch)
    print("STORED RECORDS:", len(records))
    separator()

    for original, standardized, canonical in records:

        print(
            f"{original!r} -> "
            f"{standardized} -> {canonical}"
        )

    return len(records)


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "scenario",
        choices=["success", "failed"]
    )

    args = parser.parse_args()

    scenario = args.scenario

    batch = f"SQA-DEMO-{scenario.upper()}-V1"
    run_id = "SQA-" + uuid4().hex

    folder = (
        ROOT / "demo" / "output" /
        scenario / run_id
    )

    folder.mkdir(parents=True, exist_ok=False)

    source = (
        ROOT / "demo" / "datasets" /
        scenario / "troubleshoot_outcomes.csv"
    )

    result = {
        "run_id": run_id,
        "batch_id": batch,
        "scenario": scenario,
        "extraction": "NOT_RUN",
        "transformation": "NOT_RUN",
        "loading": "NOT_RUN",
        "status": "ERROR"
    }

    code = 2

    separator()

    print("CIGNALCARE+ ETL PIPELINE")
    print("SOFTWARE QUALITY ASSURANCE")
    print("SCENARIO:", scenario.upper())
    print("SOURCE: SYNTHETIC CSV")
    print("TARGET: POSTGRESQL")

    separator()

    try:

        before = show_database(batch)

        result["target_rows_before"] = before

        print("\nSTAGE 1 - EXTRACTION")

        extracted = extract_synthetic(
            source, folder, batch
        )

        result["extraction"] = "PASS"

        print("Records extracted: 6")
        print("Extraction validation: PASS")

        print("\nSTAGE 2 - TRANSFORMATION")

        columns, rows = transform.read_csv(
            extracted
        )

        if columns != transform.REQUIRED_COLUMNS:
            raise ValueError(
                "Transformation input schema mismatch"
            )

        try:

            mapping = transform.build_model_mapping(
                rows
            )

        except ValueError as error:

            result["transformation"] = "FAIL"
            result["loading"] = "BLOCKED"

            if (
                scenario != "failed"
                or "Canonical ID collision" not in str(error)
            ):
                raise

            result["reason"] = str(error)

            print("Transformation: FAILED")
            print("Reason:", error)
            print("\nSTAGE 3 - LOADING")
            print("Loading: BLOCKED")

            after = show_database(batch)

            result["target_rows_after"] = after

            if before != 0 or after != 0:
                raise ValueError(
                    "Failed batch contains unexpected records"
                )

            result["status"] = "FAILED_AS_EXPECTED"

            code = 1

        else:

            transformed, rejected, modified = (
                transform.transform_rows(
                    rows, mapping, run_id
                )
            )

            output_columns = (
                transform.REQUIRED_COLUMNS
                + transform.TRANSFORMED_COLUMNS
            )

            errors = transform.validate_transformation(
                rows,
                transformed,
                rejected,
                output_columns
            )

            if errors or rejected or len(transformed) != 6:

                result["transformation"] = "FAIL"
                result["loading"] = "BLOCKED"

                raise ValueError(
                    "Transformation acceptance failed: "
                    + "; ".join(errors)
                )

            if scenario != "success":

                result["transformation"] = "PASS"
                result["loading"] = "BLOCKED"

                raise ValueError(
                    "Failed dataset did not trigger expected error"
                )

            target = folder / "transformed.csv"

            transform.write_csv(
                target,
                output_columns,
                transformed
            )

            file_errors = transform.validate_output_file(
                target,
                output_columns
            )

            if file_errors:
                raise ValueError("; ".join(file_errors))

            result["transformation"] = "PASS"

            result["transformed_csv"] = str(
                target.relative_to(ROOT)
            )

            print("Transformation validation: PASS")
            print("Input records:", len(rows))
            print("Transformed records:", len(transformed))
            print("Rejected records:", len(rejected))
            print("Canonical models:", len(mapping))
            print("Output:", target)

            print("\nSTAGE 3 - LOADING")

            config = {
                "input_file": target,
                "batch_id": batch,
                "transformation_run_id": run_id,
                "digest": transform.sha256_file(target),
                "expected_count": 6,
                "expected_models": EXPECTED_MODELS,
                "batch_window": (
                    min(row["created_at"] for row in rows)
                    + " to "
                    + max(row["created_at"] for row in rows)
                )
            }

            if loader.main(demo=config) != 0:

                result["loading"] = "FAIL"

                raise RuntimeError(
                    "Loading failed; inspect state/loading_demo"
                )

            after = show_database(batch)

            result["target_rows_after"] = after

            if after != 6:

                result["loading"] = "FAIL"

                raise ValueError(
                    "Database reconciliation failed"
                )

            result["loading"] = "PASS"
            result["status"] = "SUCCESS"

            code = 0

    except Exception as error:

        message = (
            str(error)
            if isinstance(
                error,
                (ValueError, RuntimeError, FileNotFoundError)
            )
            else type(error).__name__
        )

        result["reason"] = message

        print("DEMO ERROR:", message)

    finally:

        report = folder / "demo-result.json"

        report.write_text(
            json.dumps(result, indent=2),
            encoding="utf-8"
        )

        print()

        separator()

        print("FINAL STATUS:", result["status"])
        print("EVIDENCE:", report)

        separator()

    return code


if __name__ == "__main__":
    sys.exit(main())
