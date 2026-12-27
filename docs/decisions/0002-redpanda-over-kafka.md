# ADR 0002 — Redpanda over Apache Kafka

- **Date:** 2026-12-27
- **Status:** Accepted

## Context

The pipeline needs a durable, replayable event log for Kafka topics such as `payments.raw` (3 partitions) and `payments.dlq`. The plan allows Kafka or Redpanda. The laptop has 15.6 GiB physical RAM and WSL2 is capped at 10 GB (ADR 0001), shared with Docker containers, VS Code, and later Airflow/Grafana.

## Decision

Use Redpanda (`redpandadata/redpanda:v26.3.2`) as a single-broker Kafka-compatible event log instead of Apache Kafka.

## Consequences

- Runs as a single container without ZooKeeper or a separate KRaft controller; lower RAM/CPU overhead under the 10 GB WSL2 cap.
- Speaks the Kafka protocol, so Kafka clients and `rpk` work normally.
- Trade-off: single broker means replication factor 1 (no high availability; dev only). Redpanda is not the same JVM distribution as Apache Kafka used in some production banks, though client-compatible. If we later need Apache Kafka parity, revisit this ADR.
