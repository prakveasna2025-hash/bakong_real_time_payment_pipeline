# 1. Interview takeaways:

"How do you document design decisions?" → ADRs: context, decision, consequences; numbered and dated.

"Why 15.6 rather than 16 GB?" → nominal 16 GB minus hardware-reserved memory the OS cannot address — normal on every machine.

"What's your hardware constraint and what does it force?" → meets the minimum with no headroom, so fallbacks (Redpanda, lower event rate) stay as contingency.


# Why 3 partitions on payments.raw?

 parallelism for consumers, and because the topic is keyed by sender_hash, ordering per sender is preserved within a partition.

 # Why replication factor 1?

 single-broker dev setup; no HA. In production, RF ≥ 3 across brokers.

 # What happens on docker compose down vs down -v?

 named volumes persist data; -v deletes it.

 # How do you keep DB credentials out of Git?

 .env ignored + chmod 600 + .env.example placeholder + ${VAR} interpolation.

 # What limits did you set and why?

 wslconfig 10 GB RAM / 4 GB swap / 8 CPUs on a 15.6 GB laptop, so the full stack and Windows coexist.


 # How did you define your event contract? (about Kafka)

 explicit schema documented in a data dictionary, enforced in the simulator and in Spark validation; invalid events route to the DLQ.

 # How do you get current exchange rates for a daily job?
 Data EF realtime API (NBC-derived), browser User-Agent header required due to WAF; fallback to previous working day on weekends; historical CSV only for backfill ≤2023.

 # How do you make local dev repeatable?

 Makefile targets with .PHONY and real tabs; make up/make down wrap compose; volumes persist unless explicitly deleted with -v.

 # Why Redpanda instead of Kafka?
  Kafka-compatible, single container, no ZooKeeper/KRaft, lower footprint under constrained laptop RAM; trade-off single broker no HA.
 
 # Why Python consumers instead of Spark?
 10 GB WSL2 cap and 15.6 GB laptop; lower memory/simpler dev; trade-off: must implement windowing/dedupe/watermark manually and lose Spark portfolio parity. Documented in ADR 0003

 # What did your API check teach you?
 Confirm source availability and date semantics (valid_date) before building a loader; don’t assume default curl works against protected endpoints.

 # How do you anonymize payment data?
 salted SHA-256 in the generator; salt stored in .env and never committed; missing salt fails loudly.

 # Why log-normal for transaction amounts?
 amounts are positive and heavily right-skewed; log-normal matches the tail (small payments dominate, rare large transfers). Uniform would create unrealistic flat distribution.

 # How do you make a simulator reproducible?
 seeded RNG + config-driven parameters (config.yaml).

 # How do you manage Python versions in a project?
 pyproject.toml (requires-python, dependencies) + .python-version pin + uv.lock + uv sync.

# What happens if a required secret is missing?
 fail-fast at startup; never fall back to an insecure default.

# How did you make simulated payments realistic?
local-time hour weights, 1.2× weekend volume, 58.2% KHR count mix per NBC 2025, USD larger value share via log-normal amounts, 1.5% failure baseline.

# How do you model failures?
config-driven status weights + failure codes only on FAILED; easy outage scenario by raising FAILED weight.

# How do you keep timezones correct?
local time for patterns, UTC for storage, convert at boundary.

# Why key by sender_hash?
 routes all events of one sender to the same partition → per-sender ordering for velocity/fraud rules; also lets 3 consumers parallelise.

 # How do you control producer rate in Python?
  deadline pacing with time.monotonic() at i / events_per_second, not fixed sleep (drift); measure achieved rate.

  # How do you make a simulation run reproducible?
   seed RNG + deterministic event_id derivation + --start-time logical clock; verify by payload hash.

# What happens if the producer queue is full?
catch BufferError, call poll() to drain, retry; flush before exit and check remaining count.

# Why not latest offsets or manual sends?
acks=all + delivery callbacks; consumer reads from start for verification.

# How do you simulate at-least-once delivery?
publisher re-sends identical key+value with same event_id at duplicate_rate; consumer/dedupe handles idempotently via PK event_id + ON CONFLICT DO NOTHING.

# How do you test late-event handling?
generator shifts event_time back 1–10 min for 2% of events; watermark logic sees them within the 10-minute window.

"How do you test dead-letter routing?" → publisher corrupts 0.5% of messages (truncated JSON / missing field / bad enum); ingest routes to payments.dlq / ops.dead_letter.

# How would you simulate an outage?
--outage flag switches to outage weights (35% FAILED, 80% TIMEOUT); no code changes, baseline preserved.

"Why seeded RNG everywhere?" → deterministic mode (--seed + --start-time) reproduces byte-identical runs for testing and ground-truth comparison.

