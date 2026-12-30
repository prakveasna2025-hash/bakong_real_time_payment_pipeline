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
    sent = 0
    digest = hashlib.sha256()

    for i in range(total):
        target = start + i / rate
        delay = target - time.monotonic()
        if delay > 0:
            time.sleep(delay)

        if start_dt is not None:
            evt = build_event(rng, cfg, salt, event_time=start_dt + timedelta(seconds=i / rate), deterministic=True)
        else:
            evt = build_event(rng, cfg, salt)

        key = evt["sender_hash"].encode("utf-8")
        value = json.dumps(evt).encode("utf-8")
        digest.update(value)
        while True:
            try:
                producer.produce(args.topic, key=key, value=value, on_delivery=delivery_report)
                break
            except BufferError:
                producer.poll(0.1)
        sent += 1
        producer.poll(0)

    remaining = producer.flush(10.0)
    elapsed = time.monotonic() - start
    if remaining:
        raise RuntimeError(f"{remaining} messages were not delivered before timeout")
    achieved = sent / elapsed if elapsed > 0 else float("inf")
    mode = "deterministic" if start_dt else "live"
    print(
        f"published {sent} events to {args.topic} at {args.bootstrap_servers} in {elapsed:.2f}s "
        f"(target {rate:.1f}/s, achieved {achieved:.1f}/s, mode={mode}, seed={seed}, "
        f"payload_sha256={digest.hexdigest()[:16]})"
    )


if __name__ == "__main__":
    main()
