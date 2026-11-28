# CignalCare+ ETL Pipeline
## Software Quality Assurance - Final Project

### Project Authors

- Loyd Kristian Descallar
- JohnPaul Bello
- John Mark Angelo Jebulan
- Maricar Delos Santos

### 1. Project Objective

The objective of this project is to verify the reliability,
accuracy, consistency, and integrity of the existing
CignalCare+ ETL pipeline through automated unit testing
and successful and failed dataset demonstrations.

### 2. Testing Environment

| Component | Technology |
|---|---|
| Programming Language | Python 3.14 |
| Testing Framework | unittest |
| Mocking Framework | unittest.mock |
| Source Database | Supabase PostgreSQL |
| Demonstration Source | Synthetic CSV datasets |
| Target Database | PostgreSQL 17 |
| CI Platform | GitHub Actions |
| Operating System | Windows |

### 3. Actual Unit Testing Results

| Test Suite | Executed | Passed | Failed |
|---|---:|---:|---:|
| Extraction | 8 | 8 | 0 |
| Transformation | 10 | 10 | 0 |
| Loading | 15 | 15 | 0 |
| TOTAL | 33 | 33 | 0 |

Passing Rate: 100%

Final automated regression execution time: 0.287 seconds.

Overall Testing Status: PASSED

### 4. Testing Methodology

The unit tests use synthetic records, temporary files,
mocked source responses, and mocked database connections.

Actual source and target databases are not modified
during unit testing.

The separate ETL demonstration uses a simulated CSV
source and an actual PostgreSQL target database.

### 5. Dataset Demonstration Results

| Metric | Success Dataset | Failed Dataset |
|---|---|---|
| Input Records | 6 | 6 |
| Extraction | PASS | PASS |
| Transformation | PASS | FAIL |
| Loading | PASS | BLOCKED |
| Records Stored | 6 | 0 |
| Final Status | SUCCESS | FAILED_AS_EXPECTED |

### 6. Failure Analysis

The failed dataset contains two different model names:
Pace HD and Pace-HD.

Both names generate the same canonical identifier,
model_pace_hd, causing the existing S-01 canonical
identifier collision rule to reject the transformation.

Loading is blocked to protect the target database
from inconsistent transformed data.

### 7. Database Protection

| Database | Purpose | Verified Records |
|---|---|---:|
| cignalcare_warehouse | Original Lab 5 warehouse | 138 |
| cignalcare_warehouse_sqa | SQA demonstration warehouse | 6 |

The original Lab 5 database remained unchanged
during the demonstration.

### 8. Continuous Integration

GitHub Actions is configured to execute the Extraction,
Transformation, Loading, and Final Regression test suites.

Testing reports are generated as downloadable artifacts.

The workflow configuration has been created locally.
Remote workflow execution remains pending verification.

### 9. Conclusion

All 33 implemented unit tests passed successfully.

The successful dataset was transformed and loaded into
the PostgreSQL demonstration warehouse, while the failed
dataset was correctly blocked during transformation.

These results provide evidence that the tested ETL
behaviors meet the implemented project rules.

The test case coverage matrix documents differences
between the generic assignment requirements and the
existing CignalCare+ implementation.

### 10. Supporting Evidence

- [Test Case Coverage Matrix](test_case_matrix.md)
- [Dataset Demonstration](demo_results.md)
- [Extraction Results](../../reports/extraction_results.txt)
- [Transformation Results](../../reports/transformation_results.txt)
- [Loading Results](../../reports/loading_results.txt)
- [Final Regression Results](../../reports/final_regression_results.txt)

