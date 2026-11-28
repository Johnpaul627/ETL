"""Lab 5: load the fixed, approved S-01 v1.0.1 handover; no extraction or transformation."""
import csv
import hashlib
import io
import json
import os
import shutil
import sys
from collections import Counter
from datetime import datetime, timezone
from pathlib import Path
from uuid import uuid4

ROOT = Path(__file__).resolve().parents[2]
BATCH = '20261018T170820026121Z'
TRANSFORM = 'TRN-20261025T034719136739Z'
DIGEST = 'c18aac712d58f892628ccae7e36e97e22710951a456cd6694a68c3f445e9461c'
INPUT = ROOT / 'data' / 'transformed' / f'S01_troubleshoot_outcomes_{BATCH}.csv'
COLS = 'id user_id location model_id model_name issue_id issue_label outcome created_at session_id support_mode is_final video_watched steps_completed total_steps last_step_id standardized_model_name canonical_model_id'.split()
INTS = set('user_id is_final video_watched steps_completed total_steps'.split())
NULLABLE = {'model_name', 'session_id', 'last_step_id'}
EXPECTED = {'Arion HD Cardless Zapper':30,'Changhong Silver HD':20,'GIEC HD':23,'Humax HD':21,'Pace HD':24,'Samsung HD':20}

def validate(raw, digest=DIGEST, expected_count=138):
    if hashlib.sha256(raw).hexdigest() != digest:
        raise ValueError('Handover SHA-256 mismatch')
    reader = csv.DictReader(io.StringIO(raw.decode('utf-8-sig'), newline=''))
    if reader.fieldnames != COLS:
        raise ValueError('Schema mismatch')
    rows = []
    ids = set()
    for row in reader:
        if None in row or any(v is None for v in row.values()):
            raise ValueError('Invalid CSV row width')
        if any(not row[c].strip() for c in COLS if c not in NULLABLE):
            raise ValueError('Missing required value')
        if row['id'] in ids:
            raise ValueError('Duplicate ID')
        ids.add(row['id'])
        # Bind database types only; no cleaning or derived values.
        rows.append(tuple(int(row[c]) if c in INTS else datetime.fromisoformat(row[c]) if c == 'created_at' else (None if c in NULLABLE and row[c] == '' else row[c]) for c in COLS))
    if len(rows) != expected_count:
        raise ValueError('Record count mismatch')
    return rows

def main(*, demo=None):
    if demo is None:
        return _run_load(
            INPUT, BATCH, TRANSFORM, DIGEST, EXPECTED, None,
            '2026-08-27T19:29:47.448000 to 2026-09-16T22:13:44.728000',
            'cignalcare_warehouse', False
        )

    return _run_load(
        Path(demo['input_file']),
        demo['batch_id'],
        demo['transformation_run_id'],
        demo['digest'],
        demo['expected_models'],
        demo['expected_count'],
        demo['batch_window'],
        'cignalcare_warehouse_sqa',
        True
    )


def _run_load(input_file, batch_id, transformation_run_id,
              digest, expected_models, expected_count,
              batch_window, target_database, demo):
    started = datetime.now(timezone.utc)
    run_id = 'LOAD-' + uuid4().hex
    log = dict(run_id=run_id, transformation_run_id=transformation_run_id, batch_id=batch_id,
               batch_window=batch_window,
               table_name='warehouse.troubleshoot_outcomes', load_type='INCREMENTAL_INSERT_ONLY',
               started_at=started.isoformat(), records_received=0, records_inserted=0,
               records_updated=0, records_rejected=0, status='FAILED', pre_load_result='NOT_RUN',
               post_load_result='NOT_RUN', load_code_version='L05-v1.0.0', output_sha256=digest)
    state = ROOT / 'state' / ('loading_demo' if demo else 'loading'); state.mkdir(parents=True, exist_ok=True)
    exit_code = 1
    try:
        from dotenv import load_dotenv
        import psycopg
        load_dotenv(ROOT / '.env')
        raw = input_file.read_bytes()
        rows = validate(raw, digest, expected_count) if demo else validate(raw)
        log['records_received'] = len(rows)
        if Counter(r[16] for r in rows) != expected_models:
            raise ValueError('Model distribution mismatch')
        if shutil.disk_usage(state).free < 10 * 1024 * 1024:
            raise ValueError('Local log storage below 10 MiB')
        env_key = 'WAREHOUSE_DEMO_DATABASE_URL' if demo else 'WAREHOUSE_DATABASE_URL'
        dsn = os.environ.get(env_key)
        if not dsn:
            raise ValueError(env_key + ' is not configured')
        with psycopg.connect(dsn, connect_timeout=10) as conn:
            with conn.cursor() as cur:
                cur.execute('SELECT current_database()')
                if cur.fetchone()[0] != target_database:
                    raise ValueError('Refusing to write outside dedicated warehouse database')
                cur.execute("SET LOCAL statement_timeout = '60s'")
                cur.execute('LOCK TABLE warehouse.load_log IN SHARE ROW EXCLUSIVE MODE')
                cur.execute('SELECT output_sha256 FROM warehouse.load_log WHERE batch_id=%s', (batch_id,))
                previous = cur.fetchone()
                cur.execute('SELECT ' + ','.join(COLS) + ' FROM warehouse.troubleshoot_outcomes WHERE batch_id=%s', (batch_id,))
                existing = cur.fetchall()
                log['pre_load_result'] = 'PASS'
                if previous:
                    if previous[0] != digest or set(existing) != set(rows):
                        raise ValueError('Existing batch differs from approved handover')
                    log.update(status='SKIPPED_ALREADY_LOADED', post_load_result='PASS', records_already_loaded=len(rows))
                else:
                    if existing:
                        raise ValueError('Unlogged batch rows exist')
                    cur.executemany('INSERT INTO warehouse.troubleshoot_outcomes (' + ','.join(COLS) + ',batch_id) VALUES (' + ','.join(['%s']*19) + ')', [r+(batch_id,) for r in rows])
                    cur.execute('SELECT ' + ','.join(COLS) + ' FROM warehouse.troubleshoot_outcomes WHERE batch_id=%s', (batch_id,))
                    actual = cur.fetchall()
                    if len(actual) != len(rows) or set(actual) != set(rows):
                        raise ValueError('Post-load reconciliation failed')
                    log['post_load_result'] = 'PASS'
                    end = datetime.now(timezone.utc)
                    cur.execute('INSERT INTO warehouse.load_log VALUES ('+','.join(['%s']*18)+')', (batch_id,run_id,transformation_run_id,log['batch_window'],log['table_name'],log['load_type'],started,end,(end-started).total_seconds(),len(rows),len(rows),0,0,'SUCCESS','PASS','PASS',log['load_code_version'],digest))
        if log['status'] != 'SKIPPED_ALREADY_LOADED':
            log.update(status='SUCCESS', records_inserted=len(rows))
        exit_code = 0
    except Exception as exc:
        log['status'] = 'FAILED'
        log['records_rejected'] = log['records_received']
        if log['pre_load_result'] == 'PASS': log['post_load_result'] = 'FAIL'
        else: log['pre_load_result'] = 'FAIL'
        # Do not log connection strings, raw customer values or SQL diagnostics.
        log['error_code'] = getattr(exc, 'sqlstate', None) or type(exc).__name__
        if isinstance(exc, ValueError): log['error_message'] = str(exc)
    finally:
        end = datetime.now(timezone.utc)
        log.update(finished_at=end.isoformat(), duration_seconds=(end-started).total_seconds())
        (state / f'{run_id}.json').write_text(json.dumps(log, indent=2), encoding='utf-8')
        print('CIGNALCARE+ ETL PIPELINE — LAB 5')
        print(json.dumps(log, indent=2))
    return exit_code

if __name__ == '__main__':
    sys.exit(main())
