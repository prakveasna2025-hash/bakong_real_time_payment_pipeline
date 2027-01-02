# Redpanda:
Redpanda is a Kafka-compatible streaming data platform—not the animal.

# The different between Ingestion and Extract:
Ingestion is the broader end-to-end process of bringing data into a system or platform (often continuously or in scheduled batches), while Extraction is specifically the first read/pull step of an ETL/ELT pipeline that reads data out of a source system.


# CURL (bash):
(Client for URL) is a command-line tool that transfers data to or from a network server using URLs—most commonly for testing APIs, downloading files, or checking whether a service is reachable.

# What Makefile mean:
A Makefile is a configuration file used by the make build/task runner to define named commands (called targets) and the shell steps required to run them.

In data engineering projects like your bakong_real_time_payment_pipeline repo, it acts as a shortcut and interface layer so you (and anyone cloning your repo) can run make up or make down instead of memorizing long docker compose flags or script paths.


# Kafka producer:
Kafka producer = a client that sends records to a topic. Each record has a key and value. Keying by sender_hash matters because Kafka routes all records with the same key to the same partition — that gives per-sender ordering (needed later for velocity/fraud rules) and lets consumers parallelise across the 3 partitions.


# Rate Control:
Rate control = pacing sends so the pipeline sees the configured events_per_second (200/s) rather than blasting at maximum speed. Standard approach: deadline pacing with time.monotonic() (not time.time(), which can jump).

# Seeded repeatability:

Seeded repeatability = same seed gives the same sequence of generated values. But right now generator.py uses uuid.uuid4() and datetime.now() — those are not seeded. So “repeatable” needs a decision: what exactly must repeat.

# Producer | broker:
the publisher is a Kafka producer; Redpanda is the broker that stores records on disk.

# confluent-kafka:
confluent-kafka → The official Python client library for Apache Kafka (and Kafka-compatible brokers like Redpanda). Under the hood, it wraps the high-performance C library librdkafka.

# Honest limit:
if producing a message takes longer than 1/rate, the achieved rate will be lower than target — rate control is a ceiling, not a guarantee. We print achieved rate so this is visible.

# What a late event is:
the payment happened at event_time at the source, but reached the broker/consumer later. So ingest_time (arrival) is significantly later than event_time. The plan (§6.2) handles late events with a 10-minute watermark on event_time.

# What a malformed message is: 
a wire message whose value is not valid schema JSON — parse error, missing required field, wrong type, or invalid enum. Downstream, the ingest job must route it to payments.dlq / ops.dead_letter instead of failing the whole stream.

# Fraud injection means
Fraud injection means generating events that intentionally match known suspicious patterns, so later fraud rules (R1_VELOCITY, R2_LARGE_AMOUNT, R3_NEW_DEVICE_LARGE in plan §6.4) can be tested against known truth.

# broker mean:
a broker is the Redpanda server (running on localhost:19092) that sits in the middle between your event generator (publisher.py) and your downstream consumers.

