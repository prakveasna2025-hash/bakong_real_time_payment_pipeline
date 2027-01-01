"""Publish simulated payment events to Redpanda (Kafka API).

Day 8: keyed by sender_hash, rate control (events_per_second), seeded repeatability.
Day 9: duplicate/late/malformed defects, injectable outage mode.
Day 10: fraud scenarios (velocity_burst, large_amount, new_device_large_transfer)
        triggered at fraud_rate per slot; --fraud-rate overrides config for tests.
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
from fraud import maybe_inject
from generator import build_event, get_salt, load_config
from ground_truth import GroundTruthWriter
from manifest import DailyManifest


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
    parser.add_argument("--max-events", type=int, default=None, help="logical slots to generate")
    parser.add_argument("--seed", type=int, default=None)
    parser.add_argument("--start-time", default=None, help="ISO-8601 timestamp; enables deterministic mode")
    parser.add_argument("--outage", action="store_true", help="use outage status/failure weights from config")
    parser.add_argument("--fraud-rate", type=float, default=None, help="override fraud_rate from config")
    parser.add_argument("--ground-truth", default=None, help="path to ground-truth JSONL (default: simulator/ground_truth/gt_<UTC>_seed<seed>.jsonl)")
    parser.add_argument("--manifest", default="simulator/manifest.jsonl", help="path to daily manifest JSONL (appended)")
    args = parser.parse_args()

    cfg = load_config(args.config)
    salt = get_salt()
    seed = args.seed if args.seed is not None else int(cfg.get("seed", 42))
    rng = random.Random(seed)

    rate = float(cfg["events_per_second"])
    if args.max_events is not None:
        total_slots = args.max_events
    else:
        total_slots = int(round(rate * float(cfg["duration_minutes"]) * 60))

    start_dt = parse_start_time(args.start_time) if args.start_time else None

    dup_rate = float(cfg.get("duplicate_rate", 0.0))
    malformed_rate = float(cfg.get("malformed_rate", 0.0))
    fraud_rate = (
        float(args.fraud_rate)
        if args.fraud_rate is not None
        else float(cfg.get("fraud_rate", 0.0))
    )

    producer = Producer({
        "bootstrap.servers": args.bootstrap_servers,
        "client.id": "bakong-simulator",
        "acks": "all",
    })

    manifest = DailyManifest(args.manifest, timezone_name=cfg.get("timezone", "Asia/Phnom_Penh"))

    start = time.monotonic()
    slots = 0
    sent = 0
    duplicates = 0
    malformed = 0
    fraud_cases = 0
    digest = hashlib.sha256()

    gt_writer = None
    gt_path_used = None

    def open_gt():
        nonlocal gt_writer, gt_path_used
        if gt_writer is None:
            if args.ground_truth:
                gt_path_used = Path(args.ground_truth)
            else:
                run_tag = (start_dt or datetime.now(timezone.utc)).strftime("%Y%m%dT%H%M%SZ")
                gt_path_used = Path("simulator/ground_truth") / f"gt_{run_tag}_seed{seed}.jsonl"
            run_meta = {
                "seed": seed,
                "mode": "deterministic" if start_dt else "live",
                "start_time": start_dt.isoformat() if start_dt else None,
                "outage": bool(args.outage),
                "fraud_rate": fraud_rate,
                "topic": args.topic,
                "created_at": datetime.now(timezone.utc).isoformat(),
            }
            gt_writer = GroundTruthWriter(gt_path_used, run_meta)
        return gt_writer

    while slots < total_slots:
        target = start + slots / rate
        delay = target - time.monotonic()
        if delay > 0:
            time.sleep(delay)

        base_time = (
            start_dt + timedelta(seconds=slots / rate)
            if start_dt is not None
            else datetime.now(timezone.utc)
        )

        fraud_result = maybe_inject(rng, cfg, salt, base_time, fraud_rate=fraud_rate)
        if fraud_result is not None:
            events_to_send, fraud_meta = fraud_result
            fraud_cases += 1
            open_gt().record(fraud_meta, slot=slots)
        elif start_dt is not None:
            events_to_send = [
                build_event(rng, cfg, salt, event_time=base_time, deterministic=True, outage=args.outage)
            ]
        else:
            events_to_send = [build_event(rng, cfg, salt, outage=args.outage)]

        for evt in events_to_send:
            key = evt["sender_hash"].encode("utf-8")
            is_malformed = False
            if malformed_rate > 0 and rng.random() < malformed_rate:
                malformed += 1
                is_malformed = True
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

            manifest.record(
                evt["event_id"],
                evt["event_time"],
                valid=not is_malformed,
                wire_count=send_count,
                duplicates=send_count - 1,
                malformed=is_malformed,
            )

        slots += 1
        producer.poll(0)

    remaining = producer.flush(10.0)
    elapsed = time.monotonic() - start
    if remaining:
        raise RuntimeError(f"{remaining} messages were not delivered before timeout")
    achieved = sent / elapsed if elapsed > 0 else float("inf")
    manifest_records = manifest.close(
        run_meta={
            "seed": seed,
            "mode": "deterministic" if start_dt else "live",
            "outage": bool(args.outage),
            "fraud_rate": fraud_rate,
        }
    )
    if gt_writer is not None:
        gt_writer.close()
    mode = "deterministic" if start_dt else "live"
    print(
        f"published {total_slots} slots ({sent} wire messages, {duplicates} duplicates, "
        f"{malformed} malformed, {fraud_cases} fraud cases) to {args.topic} "
        f"at {args.bootstrap_servers} in {elapsed:.2f}s "
        f"(target {rate:.1f}/s, achieved {achieved:.1f} wire/s, mode={mode}, "
        f"outage={'on' if args.outage else 'off'}, seed={seed}, "
        f"payload_sha256={digest.hexdigest()[:16]})"
    )
    print(f"ground_truth={gt_path_used if gt_path_used else 'none'} ({fraud_cases} fraud cases)")
    print(f"manifest={args.manifest} ({len(manifest_records)} day(s))")


if __name__ == "__main__":
    main()
