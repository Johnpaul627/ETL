CREATE SCHEMA IF NOT EXISTS warehouse;
CREATE TABLE IF NOT EXISTS warehouse.load_log (
 batch_id text PRIMARY KEY, run_id text NOT NULL, transformation_run_id text NOT NULL,
 batch_window text NOT NULL, table_name text NOT NULL, load_type text NOT NULL,
 started_at timestamptz NOT NULL, finished_at timestamptz NOT NULL,
 duration_seconds double precision NOT NULL, records_received integer NOT NULL,
 records_inserted integer NOT NULL, records_updated integer NOT NULL,
 records_rejected integer NOT NULL, status text NOT NULL, pre_load_result text NOT NULL,
 post_load_result text NOT NULL, load_code_version text NOT NULL, output_sha256 text NOT NULL
);
CREATE TABLE IF NOT EXISTS warehouse.troubleshoot_outcomes (
 id text PRIMARY KEY, user_id integer NOT NULL, location text NOT NULL,
 model_id text NOT NULL, model_name text, issue_id text NOT NULL, issue_label text NOT NULL,
 outcome text NOT NULL, created_at timestamp NOT NULL, session_id text, support_mode text NOT NULL,
 is_final integer NOT NULL, video_watched integer NOT NULL, steps_completed integer NOT NULL,
 total_steps integer NOT NULL, last_step_id text, standardized_model_name text NOT NULL,
 canonical_model_id text NOT NULL, batch_id text NOT NULL,
 CONSTRAINT positive_steps CHECK (steps_completed >= 0 AND total_steps >= 0)
);
CREATE INDEX IF NOT EXISTS troubleshoot_batch_idx ON warehouse.troubleshoot_outcomes(batch_id);
