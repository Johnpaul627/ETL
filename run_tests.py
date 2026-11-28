# ============================================================
# CIGNALCARE+ ETL PIPELINE
# SOFTWARE QUALITY ASSURANCE - AUTOMATED TEST RUNNER
# ============================================================
# Author: Loyd Kristian Descallar
#         JohnPaul Bello
#         John Mark Angelo Jebulan
#         Maricar Delos Santos
# Date: 2026-11-28
# Description: Execute ETL unit test suites and generate reports.
# ============================================================

import argparse
import io
import sys
import time
import unittest

from datetime import datetime
from pathlib import Path

ROOT = Path(__file__).resolve().parent
REPORTS = ROOT / "reports"

SUITES = {
    "extraction": "test_extraction.py",
    "transformation": "test_transformation.py",
    "loading": "test_loading*.py",
    "all": "test_*.py"
}

REPORT_NAMES = {
    "extraction": "extraction_results.txt",
    "transformation": "transformation_results.txt",
    "loading": "loading_results.txt",
    "all": "final_regression_results.txt"
}


def main():

    parser = argparse.ArgumentParser()

    parser.add_argument(
        "suite",
        choices=SUITES.keys(),
        nargs="?",
        default="all"
    )

    args = parser.parse_args()

    REPORTS.mkdir(parents=True, exist_ok=True)

    separator = "=" * 70

    header = "\n".join([
        separator,
        "CIGNALCARE+ ETL PIPELINE",
        "SOFTWARE QUALITY ASSURANCE - UNIT TESTING",
        f"TEST SUITE: {args.suite.upper()}",
        f"EXECUTED: {datetime.now():%Y-%m-%d %H:%M:%S}",
        separator
    ])

    print(header)

    suite = unittest.defaultTestLoader.discover(
        str(ROOT / "tests"),
        pattern=SUITES[args.suite]
    )

    buffer = io.StringIO()

    started = time.perf_counter()

    runner = unittest.TextTestRunner(
        stream=buffer,
        verbosity=2
    )

    result = runner.run(suite)

    duration = time.perf_counter() - started

    output = buffer.getvalue()

    print(output)

    total = result.testsRun
    failures = len(result.failures)
    errors = len(result.errors)
    skipped = len(result.skipped)

    expected_failures = len(result.expectedFailures)
    unexpected_successes = len(result.unexpectedSuccesses)

    passed = (
        total - failures - errors - skipped
        - expected_failures - unexpected_successes
    )

    rate = (passed / total * 100) if total else 0

    success = (
        total > 0
        and result.wasSuccessful()
        and passed == total
    )

    summary = "\n".join([
        separator,
        "FINAL TESTING SUMMARY",
        separator,
        f"Total Tests          : {total}",
        f"Passed               : {passed}",
        f"Failed               : {failures}",
        f"Errors               : {errors}",
        f"Skipped              : {skipped}",
        f"Expected Failures    : {expected_failures}",
        f"Unexpected Successes : {unexpected_successes}",
        f"Passing Rate         : {rate:.2f}%",
        f"Execution Time       : {duration:.3f} seconds",
        f"Overall Status       : {'PASSED' if success else 'FAILED'}",
        separator
    ])

    print(summary)

    report = REPORTS / REPORT_NAMES[args.suite]

    report.write_text(
        header + "\n\n" + output + "\n" + summary + "\n",
        encoding="utf-8"
    )

    print("REPORT SAVED:", report)

    return 0 if success else 1


if __name__ == "__main__":
    sys.exit(main())
