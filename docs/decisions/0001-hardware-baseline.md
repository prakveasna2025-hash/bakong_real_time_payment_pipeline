# ADR 0001 — Hardware baseline and its constraints

- **Date:** 2026-12-22
- **Status:** Accepted

## Context

The plan targets 500 events/s sustained on a 16 GB laptop (section 2.3) and sets 16 GB as the recommended minimum for the full stack. On 8 GB it prescribes fallbacks (section 12.1): Redpanda instead of Kafka, reduced Spark memory, and 100 events/s.

## Decision

Physical RAM on the development laptop: **15.6 GiB** reported by Windows (nominal 16 GB; the gap is hardware-reserved memory the OS cannot see). Measured in Windows PowerShell via Win32_ComputerSystem.TotalPhysicalMemory, not inside Ubuntu — WSL2 exposes only the virtual machine's memory, not the laptop's.

Because the machine meets the 16 GB minimum:
- We keep the plan's full target: Kafka (not the Redpanda fallback) and 500 events/s.
- We have no headroom, so the section 16 fallbacks (Redpanda, lower event rate, run services selectively) remain our contingency if the full stack is unstable.

## Consequences

The load test (section 12.3) will confirm whether 500 events/s is sustainable on this machine. If not, we reduce the target per section 12.1 and record a follow-up ADR.
