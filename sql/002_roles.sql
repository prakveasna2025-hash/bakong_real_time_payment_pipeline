-- 002_roles.sql — Day 4 Task 2: separate DB roles
-- Passwords are supplied via psql variables: writer_pw, transformer_pw, reader_pw.
-- Never commit real passwords.

\set ON_ERROR_STOP on

SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', 'bakong_writer', :'writer_pw')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bakong_writer')
\gexec

SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', 'bakong_transformer', :'transformer_pw')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bakong_transformer')
\gexec

SELECT format('CREATE ROLE %I LOGIN PASSWORD %L', 'bakong_reader', :'reader_pw')
WHERE NOT EXISTS (SELECT 1 FROM pg_roles WHERE rolname = 'bakong_reader')
\gexec

-- Keep passwords in sync with local .env on reruns
SELECT format('ALTER ROLE %I WITH LOGIN PASSWORD %L', 'bakong_writer', :'writer_pw')
\gexec
SELECT format('ALTER ROLE %I WITH LOGIN PASSWORD %L', 'bakong_transformer', :'transformer_pw')
\gexec
SELECT format('ALTER ROLE %I WITH LOGIN PASSWORD %L', 'bakong_reader', :'reader_pw')
\gexec

-- writer (Spark): raw, clean, ops, alerts
GRANT USAGE ON SCHEMA raw, clean, ops, alerts TO bakong_writer;
GRANT SELECT, INSERT, UPDATE ON raw.payments_events, clean.payments, ops.dead_letter, ops.minute_metrics, alerts.fraud_alerts TO bakong_writer;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA raw, ops TO bakong_writer;

-- transformer (dbt + Airflow loaders): read all layers, write marts + ref rates + reconciliation
GRANT USAGE ON SCHEMA raw, clean, ops, alerts, ref, mart TO bakong_transformer;
GRANT SELECT ON ALL TABLES IN SCHEMA raw, clean, ops, alerts, ref TO bakong_transformer;
GRANT SELECT, INSERT, UPDATE, DELETE ON ALL TABLES IN SCHEMA mart TO bakong_transformer;
GRANT CREATE ON SCHEMA mart TO bakong_transformer;
GRANT SELECT, INSERT, UPDATE ON ref.exchange_rate_daily TO bakong_transformer;
GRANT SELECT, INSERT, UPDATE ON ops.reconciliation_log TO bakong_transformer;
GRANT USAGE, SELECT ON ALL SEQUENCES IN SCHEMA ops TO bakong_transformer;

-- reader (Grafana): read-only ops/alerts/mart/ref
GRANT USAGE ON SCHEMA raw, clean, ops, alerts, ref, mart TO bakong_reader;
GRANT SELECT ON ALL TABLES IN SCHEMA ops, alerts, mart, ref TO bakong_reader;
