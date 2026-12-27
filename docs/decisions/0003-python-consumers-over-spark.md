# ADR 0003 — Python consumers over Spark Structured Streaming

- **Date:** 2026-12-27
- **Status:** Accepted

## Context

Plan sections 3.1 and 6 describe Spark Structured Streaming jobs (ingest_validate, dedupe_clean, metrics_alerts), while section 16 notes the Spark learning curve and suggests starting with a Python consumer prototype. Under the 10 GB WSL2 memory limit (ADR 0001), running Spark JVM driver/executor alongside Postgres, Redpanda, and later Airflow/Grafana risks memory contention on a 15.6 GB laptop.

## Decision

Use Python consumers instead of Spark Structured Streaming for streaming consumption and processing.

## Consequences

- Lower memory footprint and simpler local development/debugging in pure Python; no JVM/Spark container overhead.
- Trade-off: diverges from plan sections 3.1 and 6 (Spark Structured Streaming). Windowing, deduplication, and watermark/late-event handling must be implemented explicitly in Python consumer logic and idempotent Postgres writes rather than delegated to Spark built-ins.
- Because some bank job postings mention Spark, this decision trades Spark portfolio parity for laptop stability. If Spark parity is needed later, revisit this ADR.
