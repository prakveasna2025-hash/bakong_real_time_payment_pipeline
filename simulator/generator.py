"""Core event generator for payments.raw.

Schema: docs/data_dictionary.md.
Hashing: salted SHA-256; HASH_SALT is read from the environment (.env, never committed).
Amounts: log-normal per currency (median/sigma/min/max from config.yaml).
"""
from __future__ import annotations

import hashlib
import json
import logging
import math
import os
import random
import uuid
from datetime import datetime, timedelta, timezone
from pathlib import Path
from typing import Any

import yaml

logging.basicConfig(level=logging.INFO, format="%(levelname)s:%(name)s:%(message)s")
logger = logging.getLogger(__name__)

CHANNELS = ("QR", "TRANSFER", "BILL_PAY")
CURRENCIES = ("KHR", "USD")
STATUSES = ("SUCCESS", "FAILED", "REVERSED")
FAILURE_CODES = ("INSUFFICIENT_FUNDS", "TIMEOUT", "LIMIT")
MERCHANT_CATS = ("FOOD", "RETAIL", "TRANSPORT", "UTILITY", "OTHER")
PROVINCES = ("Phnom Penh", "Siem Reap", "Battambang", "Kampong Cham", "Preah Sihanouk")


def load_config(path: str | Path = "simulator/config.yaml") -> dict[str, Any]:
    with open(path, "r", encoding="utf-8") as f:
        return yaml.safe_load(f)


def get_salt() -> str:
    salt = os.environ.get("HASH_SALT", "")
    if not salt:
        raise RuntimeError(
            "HASH_SALT is not set. Add it to .env and run with `uv run --env-file .env ...`, "
            "or export HASH_SALT in the environment."
        )
    return salt


def hash_value(value: str, salt: str) -> str:
    return hashlib.sha256(f"{salt}:{value}".encode("utf-8")).hexdigest()


def log_normal_amount(rng: random.Random, currency: str, config: dict[str, Any]) -> float:
    params = config["amount_khr"] if currency == "KHR" else config["amount_usd"]
    mu = math.log(params["median"])
    value = rng.lognormvariate(mu, params["sigma"])
    value = max(params["min"], min(params["max"], value))
    return round(value, 2)


def _iso_utc(dt: datetime) -> str:
    return dt.astimezone(timezone.utc).strftime("%Y-%m-%dT%H:%M:%S.%f")[:-3] + "Z"


def build_event(rng: random.Random, config: dict[str, Any], salt: str) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    event_time = now - timedelta(seconds=rng.uniform(0.1, 0.5))

    currency = rng.choices(
        CURRENCIES,
        weights=[config["currency_mix"]["KHR"], config["currency_mix"]["USD"]],
    )[0]
    channel = rng.choice(CHANNELS)

    status = rng.choices(STATUSES, weights=[0.985, 0.012, 0.003])[0]
    failure_code = rng.choice(FAILURE_CODES) if status == "FAILED" else None

    merchant_id = None
    merchant_cat = None
    if channel in ("QR", "BILL_PAY") and rng.random() < 0.7:
        merchant_id = f"M{rng.randint(1, 99999):05d}"
        merchant_cat = rng.choice(MERCHANT_CATS)

    sender_raw = f"sender-{rng.randint(1, 100000)}"
    receiver_raw = f"receiver-{rng.randint(1, 100000)}"
    device_raw = f"device-{rng.randint(1, 100000)}"

    return {
        "event_id": str(uuid.uuid4()),
        "event_time": _iso_utc(event_time),
        "ingest_time": _iso_utc(now),
        "sender_hash": hash_value(sender_raw, salt),
        "receiver_hash": hash_value(receiver_raw, salt),
        "channel": channel,
        "merchant_id": merchant_id,
        "merchant_cat": merchant_cat,
        "amount": log_normal_amount(rng, currency, config),
        "currency": currency,
        "status": status,
        "failure_code": failure_code,
        "device_hash": hash_value(device_raw, salt),
        "province": rng.choice(PROVINCES),
    }


if __name__ == "__main__":
    salt = get_salt()
    cfg = load_config()
    rng = random.Random(cfg.get("seed", 42))
    evt = build_event(rng, cfg, salt)
    logger.info(json.dumps(evt, indent=2))

    required = {
        "event_id", "event_time", "ingest_time", "sender_hash", "receiver_hash",
        "channel", "merchant_id", "merchant_cat", "amount", "currency",
        "status", "failure_code", "device_hash", "province",
    }
    missing = required - set(evt)
    assert not missing, f"missing fields: {missing}"
    assert evt["channel"] in CHANNELS
    assert evt["currency"] in CURRENCIES
    assert evt["status"] in STATUSES
    assert evt["amount"] > 0
    logger.info("schema fields OK: %s", len(evt))
