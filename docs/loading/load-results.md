# CignalCare+ Lab 5 - Load Execution Results

Generated: 2026-11-28 15:42:32

Target: PostgreSQL

Database: cignalcare_warehouse

Status: Evidence collected; pending final review.

## Record Count

```text
 total_records 
---------------
           138
(1 row)

```

## Duplicate Records

```text
 duplicates 
------------
          0
(1 row)

```

## Model Distribution

```text
 standardized_model_name  | records 
--------------------------+---------
 Arion HD Cardless Zapper |      30
 Changhong Silver HD      |      20
 GIEC HD                  |      23
 Humax HD                 |      21
 Pace HD                  |      24
 Samsung HD               |      20
(6 rows)

```

## Aggregate Reconciliation

```text
 sum | sum 
-----+-----
 260 | 548
(1 row)

```

## Load Metadata

```text
                run_id                 |        batch_id        |   transformation_run_id    | records_received | records_inserted | records_updated | records_rejected | status  | pre_load_result | post_load_result | duration_seconds 
---------------------------------------+------------------------+----------------------------+------------------+------------------+-----------------+------------------+---------+-----------------+------------------+------------------
 LOAD-6e130977e5ec4478aa90aa876e4cc1d3 | 20261018T170820026121Z | TRN-20261025T034719136739Z |              138 |              138 |               0 |                0 | SUCCESS | PASS            | PASS             |         8.884535
(1 row)

```

## Rollback Test Database

```text
 remaining_records 
-------------------
                 0
(1 row)

```
