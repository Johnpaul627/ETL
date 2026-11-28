# CignalCare+ ETL Dataset Demonstration

## Dataset Information

Both demonstration datasets contain synthetic records.
No actual subscriber information is used.

| Property | Success Dataset | Failed Dataset |
|---|---|---|
| Source Format | CSV | CSV |
| Records | 6 | 6 |
| Source Columns | 16 | 16 |
| Target Storage | PostgreSQL | PostgreSQL |
| Transformation Rule | S-01 | S-01 |

### Source Files

- [Success Dataset](../../demo/datasets/success/troubleshoot_outcomes.csv)
- [Failed Dataset](../../demo/datasets/failed/troubleshoot_outcomes.csv)

## Success Dataset

The successful dataset contains valid troubleshooting
records that satisfy the existing transformation
and loading requirements.

Expected standardized model names:

| Original Model | Standardized Model | Canonical ID |
|---|---|---|
| Pace HD with extra spaces | Pace HD | model_pace_hd |
| Pace HD | Pace HD | model_pace_hd |
| Humax HD | Humax HD | model_humax_hd |
| Humax HD with extra spaces | Humax HD | model_humax_hd |
| GIEC HD | GIEC HD | model_giec_hd |
| GIEC HD | GIEC HD | model_giec_hd |

### Actual Database Loading Results

- Batch ID: SQA-DEMO-SUCCESS-V1
- Records Received: 6
- Records Inserted: 6
- Records Rejected: 0
- Pre-Load Validation: PASS
- Post-Load Validation: PASS
- Final Loading Status: SUCCESS

## Failed Dataset

The failed dataset intentionally introduces a canonical
identifier collision between Pace HD and Pace-HD.

Both model names produce model_pace_hd.

### Actual Execution Results

- Batch ID: SQA-DEMO-FAILED-V1
- Records Extracted: 6
- Extraction Validation: PASS
- Transformation: FAILED
- Loading: BLOCKED
- Stored Records: 0
- Final Status: FAILED_AS_EXPECTED

### Actual Error Message

Canonical ID collision detected: 'Pace HD' and
'Pace-HD' both produce 'model_pace_hd'.

The failed dataset did not reach the loading stage.

## Demonstration Commands

Run from the repository root using the configured
Python virtual environment and SQA database connection.

Successful demonstration:

    python demo_etl.py success

Failed demonstration:

    python demo_etl.py failed

The failed scenario intentionally returns exit code 1.

## Database Verification

Target database: cignalcare_warehouse_sqa

    SELECT batch_id, COUNT(*) AS total_records
    FROM warehouse.troubleshoot_outcomes
    GROUP BY batch_id;

Display transformed records:

    SELECT model_name,
           standardized_model_name,
           canonical_model_id
    FROM warehouse.troubleshoot_outcomes
    ORDER BY id;

Verify loading metadata:

    SELECT * FROM warehouse.load_log;

## Conclusion

The successful dataset produced six stored records.
The failed dataset produced zero stored records.

The original Lab 5 warehouse retained all 138 records.

Both demonstration scenarios achieved their intended
behavior.

