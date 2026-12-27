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

 