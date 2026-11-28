# CignalCare+ Lab 5 — Stage 3: Data Load Documentation

Implementation version: L05-v1.0.0. Status: initial implementation; database integration results pending. This specification applies only to the approved S-01 v1.0.1 artifact, not the other seven extracted tables.

## 1. Load Source and Target Specification

Input: `data/transformed/S01_troubleshoot_outcomes_20261018T170820026121Z.csv`, 138 rows, 18 columns. Transformation run `TRN-20261025T034719136739Z`, batch `20261018T170820026121Z`, window 2026-08-27 19:29:47.448 through 2026-09-16 22:13:44.728 (source timestamps). Approval evidence: `docs/transformation/s01-v1.0.1-validation-report.md`. The loader pins the approved artifact SHA-256 `c18aac712d58f892628ccae7e36e97e22710951a456cd6694a68c3f445e9461c` and the recorded identifiers; it does not accept arbitrary handovers. 

Target: separate PostgreSQL database `cignalcare_warehouse`, schema `warehouse`, for troubleshooting analytics. Python/psycopg parameterized batch inserts, executed after transformation approval. Proposed schedule: daily after the upstream midnight batch; current implementation is manual and fixed-batch only. Proposed execution window: 5 minutes; SQL statement timeout 60 seconds, connection timeout 10 seconds. Expected initial count 138, then no changes on identical rerun. No extraction or transformation is performed. A database owner provisions the schema; a dedicated loader role needs CONNECT, schema USAGE, SELECT and INSERT on both tables (INSERT on load_log also supports its lock); no operational source write access. Database capacity, role setup and scheduler activation require administrator verification.

## 2. Target Tables and Column Specification

`warehouse.troubleshoot_outcomes`: detail staging/reporting table. `id` text primary key; `batch_id` text NOT NULL, indexed for reconciliation. All columns NOT NULL except `model_name`, `session_id`, `last_step_id` (blank CSV cells bind as SQL NULL). Fields:

| Type | Columns | Purpose |
|---|---|---|
| text | id, location, model_id, model_name, issue_id, issue_label, outcome, session_id, support_mode, last_step_id | Preserve source identifiers and attributes |
| integer | user_id, is_final, video_watched, steps_completed, total_steps | Preserve source numeric values |
| timestamp without time zone | created_at | Source event time |
| text | standardized_model_name, canonical_model_id | Preserve approved S-01 output |
| text | batch_id | Trace each row to its batch |

Nonnegative step counts are enforced. Match key: id. No SCD history columns or dimension foreign keys: approved handover contains only troubleshooting rows; the user relationship was checked upstream but cannot be independently checked against a user dimension here. No additional reference data will be extracted. 

`warehouse.load_log`: audit table, batch_id primary key, remaining fields NOT NULL. Stores run identifiers, window, table, method, timestamps, duration, counts, status, validation outcomes, version, digest. See schema.sql for physical definitions. The loader inserts its success entry in the same transaction as the target rows.

## 3. Load Strategy and Rules

Incremental insert-only, initial baseline 138 rows. Existing successful batch with matching hash and identical rows is skipped, not inserted again. A conflicting batch, an existing ID in another batch or unlogged rows causes rejection. No SCD, overwrites, deletion propagation or late-arrival merging is supported for this fixed handover. New approved batches or changed records require a separately reviewed version of the load contract. Load detail rows first and audit success second within one transaction. A failure rolls back both; no partial committed batch. A lock on the audit table serializes concurrent runs. Schema mismatch is rejected, not transformed.

## 4. Pre-Load Validation Checks

| Check | Target | Purpose | Pass criteria | Severity |
|---|---|---|---|---|
| Handover identity and approval | pinned artifact | only approved input | hash equals latest approved report | Critical |
| Schema | CSV | prevent contract drift | exact 18 ordered headers, row width correct | Critical |
| Count | CSV | completeness | 138 | Critical |
| Key/required/type | CSV | safe load | unique IDs, required values present, typed bindings parse | Critical |
| Model distribution | CSV | reconcile approved report | exact six model counts | Critical |
| Connection | database | safe target | dedicated database name and successful connection | Critical |
| Local space | state/loading | audit storage | at least 10 MiB free | Critical |
| Duplicate batch | load_log and detail | avoid inflation | no existing batch or exact already-loaded match | Critical |
| Target readiness | database | avoid incompatible writes | schema provisioned; SELECT/INSERT and lock permitted | Critical |

Administrator must separately verify server disk capacity and compare physical schema to schema.sql before running. The current loader detects many schema and privilege errors during transactional SQL operations, not through a comprehensive catalog preflight. No claim is made that these manual checks have been executed.

## 5. Post-Load Validation and Reconciliation

| Check | Target | Purpose | Pass criteria | Severity |
|---|---|---|---|---|
| Record reconciliation | current batch | detect loss | 138 received = 138 inserted + 0 rejected on first successful load | Critical |
| Row count and equality | current batch | preserve every value | same count and all typed rows equal approved input | Critical |
| Key uniqueness | target | prevent duplicates | primary key enforced | Critical |
| Required values | target | completeness | NOT NULL constraints and input checks pass | Critical |
| Aggregates | current batch | preserve distribution | row equality implies identical six model counts and numeric totals | Critical |
| Relationships | user_id | preserve source links | value equality; independent FK check unavailable in approved load scope | Limitation |
| SQL errors | transaction | prevent partial commit | no exception | Critical |

Identical rerun is reported separately as 138 already loaded, zero newly inserted. A failed whole-batch transaction has zero committed inserts; the attempt log reports received rows as rejected where count was established. Transformation-rejected rows are not counted here.

## 6. Load Metadata and Log Specification

| Field | Purpose | Example (illustrative unless pinned) |
|---|---|---|
| run_id | execution identifier | LOAD-<uuid> |
| transformation_run_id | lineage | TRN-20261025T034719136739Z |
| batch_id | batch identifier | 20261018T170820026121Z |
| batch_window | source date range | 2026-08-27 to 2026-09-16 |
| table_name | destination | warehouse.troubleshoot_outcomes |
| load_type | strategy | INCREMENTAL_INSERT_ONLY |
| started_at / finished_at | UTC execution timestamps | ISO 8601 |
| duration_seconds | elapsed time | 0.5 |
| records_received / inserted / updated / rejected | accounting | 138 / 138 / 0 / 0 |
| records_already_loaded | skipped batch accounting | 138 (rerun only) |
| status | decision | SUCCESS / FAILED / SKIPPED_ALREADY_LOADED |
| pre_load_result / post_load_result | check outcome | PASS / FAIL / NOT_RUN |
| error_code / error_message | failure diagnosis | ValueError / Handover SHA-256 mismatch |
| load_code_version | reproducibility | L05-v1.0.0 |
| output_sha256 | artifact integrity | pinned SHA-256 in section 1 |

Every attempt produces a JSON log in `state/loading/`; successful loads also have a database audit entry. Monitor counts, duration and status; use run IDs, hash and error codes to diagnose and recover. Failed logs must be retained outside the rolled-back transaction. A local log write failure after commit requires checking the database audit entry before retrying.

## 7. Log Retention, Rejected Data, and Access

Proposed retention: at least 12 months for operational attempt logs, rejected batch evidence and audit records, or longer during outstanding review. Keep the original approved CSV and corresponding failed attempt log as the rejected-batch evidence; no row-level quarantine copy is created because the whole batch is rejected. Store logs under ignored `state/loading/`; restrict access to authorized ETL staff, with archive/delete privileges reserved for the administrator. Archive encrypted backups and preserve run IDs/hashes. Document deletions only after retention and audit holds expire. Administrator should snapshot the dedicated target before major loads. These are operational policies, not automated retention jobs. Do not commit credentials or customer data into new public artifacts.

## 8. Load Acceptance, Rollback, and Completion Rules

| Condition | Decision | Action |
|---|---|---|
| All critical checks and reconciliation pass | APPROVED | Commit data and audit atomically |
| Identical previously successful batch | ALREADY LOADED | Skip and log |
| Capacity, schema or other readiness uncertainty | MANUAL REVIEW | Administrator resolves before running |
| Any critical error | REJECTED | Stop, rollback, record failure |

Automatic retries: zero; operator investigates first, then may retry manually after correction (suggested 60-second wait for transient database failures, maximum two attempts before escalation). Never retry invalid data until approved evidence is corrected upstream. Operator informs ETL lead and downstream reporting users through the final JSON summary; no notification integration implemented. On completion report run ID, batch ID, status, counts and validation outcomes. Reporting users may query committed data only.

## 9. Common Load Problems and Mitigation

| Problem | Cause | Impact | Mitigation |
|---|---|---|---|
| Duplicate batch | repeated execution | inflated totals | locked audit key and exact comparison, skip |
| Conflicting ID | existing record from different batch | insert failure | rollback; investigate upstream contract |
| Schema drift | changed CSV or target definition | invalid writes | exact header check, compare schema, reject |
| Corrupted artifact | changed bytes | unreliable lineage | hash mismatch blocks load |
| Partial load | interruption | inconsistent warehouse | transaction rollback; check audit before retry |
| Locked target | concurrent execution | delay | serialized batch lock, timeout, off-peak scheduling |
| Insufficient space | exhausted local/server storage | log or load failure | local check, server capacity review, backups |
| Missing role access | privileges not granted | failure | grant only needed permissions in dedicated database |

## Evidence status

Five synthetic-input unit tests passed in the preparation environment. PostgreSQL integration, real CSV verification, rerun and rollback evidence are pending execution on the user's database. Expected results must not be presented as actual results.
