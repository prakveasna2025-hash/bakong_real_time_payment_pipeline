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

