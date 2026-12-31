"""Publish simulated payment events to Redpanda (Kafka API).

Day 8 Task 1: publish to payments.raw keyed by sender_hash.
Day 8 Task 2: rate control using events_per_second from config.yaml.
Day 8 Task 3: seeded repeatability (--seed, --start-time for deterministic mode).
"""
from __future__ import annotations

import argparse
import hashlib
import json
import random
import sys
import time
from datetime import datetime, timedelta, timezone
from pathlib import Path

from confluent_kafka import Producer

sys.path.insert(0, str(Path(__file__).resolve().parent))
from generator import build_event, get_salt, load_config


def delivery_report(err, msg) -> None:
    if err is not None:
        print(f"DELIVERY FAILED: {err}", file=sys.stderr)


def parse_start_time(value: str) -> datetime:
    dt = datetime.fromisoformat(value.replace("Z", "+00:00"))
    if dt.tzinfo is None:
        dt = dt.replace(tzinfo=timezone.utc)
    return dt.astimezone(timezone.utc)


def main() -> None:
    parser = argparse.ArgumentParser(description="Publish simulated payments to Redpanda")
    parser.add_argument("--config", default="simulator/config.yaml")
    parser.add_argument("--bootstrap-servers", default="localhost:19092")
    parser.add_argument("--topic", default="payments.raw")
    parser.add_argument("--max-events", type=int, default=None)
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--start-time", default=None, help="ISO-8601 timestamp; enables deterministic mode")
    parser.add_argument("--outage", action="store_true", help="use outage status/failure weights from config")
    args = parser.parse_args()

    cfg = load_config(args.config)
    salt = get_salt()
    seed = args.seed if args.seed is not None else int(cfg.get("seed", 42))
    rng = random.Random(seed)

    rate = float(cfg["events_per_second"])
    if args.max_events is not None:
        total = args.max_events
    else:
        total = int(round(rate * float(cfg["duration_minutes"]) * 60))

    start_dt = parse_start_time(args.start_time) if args.start_time else None

    producer = Producer({
        "bootstrap.servers": args.bootstrap_servers,
        "client.id": "bakong-simulator",
        "acks": "all",
    })

    start = time.monotonic()
    dup_rate = float(cfg.get("duplicate_rate", 0.0))
    malformed_rate = float(cfg.get("malformed_rate", 0.0))
    sent = 0
    duplicates = 0
    malformed = 0
    digest = hashlib.sha256()

    for i in range(total):
        target = start + i / rate
        delay = target - time.monotonic()
        if delay > 0:
            time.sleep(delay)

        if start_dt is not None:
            evt = build_event(rng, cfg, salt, event_time=start_dt + timedelta(seconds=i / rate), deterministic=True, outage=args.outage)
        else:
            evt = build_event(rng, cfg, salt, outage=args.outage)

        key = evt["sender_hash"].encode("utf-8")
        if malformed_rate > 0 and rng.random() < malformed_rate:
            malformed += 1
            variant = rng.choice(("truncated", "missing_field", "bad_enum"))
            if variant == "truncated":
                raw = json.dumps(evt).encode("utf-8")
                value = raw[: len(raw) // 2]
            elif variant == "missing_field":
                bad = dict(evt)
                bad.pop("event_id", None)
                value = json.dumps(bad).encode("utf-8")
            else:
                bad = dict(evt)
                bad["currency"] = "BTC"
                value = json.dumps(bad).encode("utf-8")
        else:
            value = json.dumps(evt).encode("utf-8")
        digest.update(value)
        send_count = 2 if (dup_rate > 0 and rng.random() < dup_rate) else 1
        if send_count == 2:
            duplicates += 1
        for _ in range(send_count):
            while True:
                try:
                    producer.produce(args.topic, key=key, value=value, on_delivery=delivery_report)
                    break
                except BufferError:
                    producer.poll(0.1)
        sent += send_count
        producer.poll(0)

    remaining = producer.flush(10.0)
    elapsed = time.monotonic() - start
    if remaining:
        raise RuntimeError(f"{remaining} messages were not delivered before timeout")
    achieved = sent / elapsed if elapsed > 0 else float("inf")
    mode = "deterministic" if start_dt else "live"
    print(
        f"published {total} logical events ({sent} wire messages, {duplicates} duplicates, {malformed} malformed) "
        f"to {args.topic} at {args.bootstrap_servers} in {elapsed:.2f}s "
        f"(target {rate:.1f}/s, achieved {achieved:.1f} wire/s, mode={mode}, outage={'on' if args.outage else 'off'}, seed={seed}, "
        f"payload_sha256={digest.hexdigest()[:16]})"
    )


if __name__ == "__main__":
    main()
