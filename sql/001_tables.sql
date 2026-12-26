-- 001_tables.sql — all tables from plan §4.2 (Day 4 Task 1)
-- Note: clean.payments intentionally has NO amount_khr — currency conversion is dbt-only.

CREATE TABLE IF NOT EXISTS raw.payments_events (
    raw_event_id  bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    event_id      uuid NOT NULL,
    payload       jsonb NOT NULL,
    event_time    timestamptz NOT NULL,
    ingested_at   timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS clean.payments (
    event_id      uuid PRIMARY KEY,
    event_time    timestamptz NOT NULL,
    ingest_time   timestamptz NOT NULL,
    sender_hash   text NOT NULL,
    receiver_hash text NOT NULL,
    channel       text NOT NULL CHECK (channel IN ('QR','TRANSFER','BILL_PAY')),
    merchant_id   text,
    merchant_cat  text CHECK (merchant_cat IN ('FOOD','RETAIL','TRANSPORT','UTILITY','OTHER')),
    amount        numeric(18,2) NOT NULL CHECK (amount > 0),
    currency      text NOT NULL CHECK (currency IN ('KHR','USD')),
    status        text NOT NULL CHECK (status IN ('SUCCESS','FAILED','REVERSED')),
    failure_code  text CHECK (failure_code IN ('INSUFFICIENT_FUNDS','TIMEOUT','LIMIT')),
    device_hash   text NOT NULL,
    province      text NOT NULL,
    processed_at  timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS ops.dead_letter (
    dead_letter_id bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    received_at    timestamptz NOT NULL DEFAULT now(),
    raw_message    text NOT NULL,
    error_reason   text NOT NULL
);

CREATE TABLE IF NOT EXISTS ops.minute_metrics (
    window_start   timestamptz NOT NULL,
    currency       text NOT NULL CHECK (currency IN ('KHR','USD')),
    channel        text NOT NULL CHECK (channel IN ('QR','TRANSFER','BILL_PAY')),
    txn_count      bigint NOT NULL,
    total_amount   numeric(18,2) NOT NULL,
    failure_rate   numeric(5,4) NOT NULL,
    p95_latency_ms numeric(10,2),
    PRIMARY KEY (window_start, currency, channel)
);

CREATE TABLE IF NOT EXISTS alerts.fraud_alerts (
    alert_id    uuid PRIMARY KEY DEFAULT gen_random_uuid(),
    event_id    uuid NOT NULL,
    sender_hash text NOT NULL,
    rule_code   text NOT NULL CHECK (rule_code IN ('R1_VELOCITY','R2_LARGE_AMOUNT','R3_NEW_DEVICE_LARGE','R4_ROUND_TRIP','R5_TEST_THEN_LARGE')),
    severity    text NOT NULL CHECK (severity IN ('HIGH','MEDIUM','LOW')),
    created_at  timestamptz NOT NULL DEFAULT now(),
    details     jsonb NOT NULL DEFAULT '{}'::jsonb
);

CREATE TABLE IF NOT EXISTS ref.exchange_rate_daily (
    rate_date date PRIMARY KEY,
    usd_khr   numeric(12,4) NOT NULL CHECK (usd_khr > 0),
    source    text NOT NULL,
    loaded_at timestamptz NOT NULL DEFAULT now()
);

CREATE TABLE IF NOT EXISTS ref.merchant (
    merchant_id text PRIMARY KEY,
    category    text NOT NULL,
    province    text NOT NULL
);

CREATE TABLE IF NOT EXISTS mart.daily_payments (
    date      date NOT NULL,
    channel   text NOT NULL,
    currency  text NOT NULL CHECK (currency IN ('KHR','USD')),
    txn_count bigint NOT NULL,
    total_khr numeric(18,2) NOT NULL,
    PRIMARY KEY (date, channel, currency)
);

CREATE TABLE IF NOT EXISTS mart.fraud_daily (
    date               date NOT NULL,
    rule_code          text NOT NULL,
    alert_count        integer NOT NULL,
    confirmed_injected integer NOT NULL DEFAULT 0,
    PRIMARY KEY (date, rule_code)
);

CREATE TABLE IF NOT EXISTS ops.reconciliation_log (
    id           bigint GENERATED ALWAYS AS IDENTITY PRIMARY KEY,
    run_date     date NOT NULL,
    stream_count bigint,
    batch_count  bigint,
    diff         bigint,
    status       text NOT NULL CHECK (status IN ('OK','MISMATCH')),
    checked_at   timestamptz NOT NULL DEFAULT now()
);
