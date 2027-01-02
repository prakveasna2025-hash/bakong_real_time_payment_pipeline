"""Core event generator for payments.raw.

Schema: docs/data_dictionary.md.
Hashing: salted SHA-256; HASH_SALT from .env (never committed).
Amounts: log-normal per currency (config.yaml).
Time patterns: hour_weights * weekend_multiplier in Asia/Phnom_Penh local time.
Defects: late_rate shifts event_time back; outage uses alternate weights.
Overrides (Day 10 fraud scenarios): sender/receiver/device raw, currency,
amount, status, skip_late.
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
from zoneinfo import ZoneInfo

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


def get_tz(config: dict[str, Any]) -> ZoneInfo:
    return ZoneInfo(config.get("timezone", "Asia/Phnom_Penh"))


def volume_multiplier(dt_utc: datetime, config: dict[str, Any]) -> float:
    local_dt = dt_utc.astimezone(get_tz(config))
    weekend_factor = config.get("weekend_multiplier", 1.0) if local_dt.weekday() >= 5 else 1.0
    return config["hour_weights"][local_dt.hour] * weekend_factor


def sample_event_time(
    rng: random.Random, config: dict[str, Any], start_utc: datetime, end_utc: datetime
) -> datetime:
    tz = get_tz(config)
    start_local = start_utc.astimezone(tz)
    end_local = end_utc.astimezone(tz)
    days = []
    cur = start_local.replace(hour=0, minute=0, second=0, microsecond=0)
    while cur <= end_local:
        day_weight = sum(config["hour_weights"]) * (
            config.get("weekend_multiplier", 1.0) if cur.weekday() >= 5 else 1.0
        )
        days.append((cur, day_weight))
        cur += timedelta(days=1)
    day_dt, _ = rng.choices(days, weights=[d[1] for d in days])[0]
    hour = rng.choices(range(24), weights=config["hour_weights"])[0]
    dt_local = day_dt.replace(
        hour=hour,
        minute=rng.randrange(60),
        second=rng.randrange(60),
        microsecond=rng.randrange(1_000_000),
    )
    return dt_local.astimezone(timezone.utc)


def build_event(
    rng: random.Random,
    config: dict[str, Any],
    salt: str,
    event_time: datetime | None = None,
    deterministic: bool = False,
    outage: bool = False,
    sender_raw: str | None = None,
    receiver_raw: str | None = None,
    device_raw: str | None = None,
    currency_override: str | None = None,
    amount_override: float | None = None,
    status_override: str | None = None,
    skip_late: bool = False,
) -> dict[str, Any]:
    now = datetime.now(timezone.utc)
    if deterministic:
        if event_time is None:
            raise ValueError("deterministic mode requires event_time")
        event_id = str(uuid.UUID(int=rng.getrandbits(128), version=4))
        ingest_time = event_time + timedelta(milliseconds=rng.uniform(50, 500))
    else:
        event_id = str(uuid.uuid4())
        ingest_time = now
        if event_time is None:
            event_time = now - timedelta(seconds=rng.uniform(0.1, 0.5))

    if not skip_late:
        late_rate = float(config.get("late_rate", 0.0))
        late_max_seconds = float(config.get("late_max_seconds", 600))
        if late_rate > 0 and rng.random() < late_rate:
            event_time = event_time - timedelta(seconds=rng.uniform(60.0, late_max_seconds))

    if currency_override is not None:
        currency = currency_override
    else:
        currency = rng.choices(
            CURRENCIES,
            weights=[config["currency_mix"]["KHR"], config["currency_mix"]["USD"]],
        )[0]
    channel = rng.choice(CHANNELS)

    if status_override is not None:
        status = status_override
    else:
        if outage:
            sw = config.get("outage_status_weights", config["status_weights"])
        else:
            sw = config["status_weights"]
        status = rng.choices(
            STATUSES, weights=[sw["SUCCESS"], sw["FAILED"], sw["REVERSED"]]
        )[0]

    if status == "FAILED":
        if outage:
            fw = config.get("outage_failure_code_weights", config["failure_code_weights"])
        else:
            fw = config["failure_code_weights"]
        failure_code = rng.choices(
            FAILURE_CODES,
            weights=[fw["INSUFFICIENT_FUNDS"], fw["TIMEOUT"], fw["LIMIT"]],
        )[0]
    else:
        failure_code = None

    merchant_id = None
    merchant_cat = None
    if channel in ("QR", "BILL_PAY") and rng.random() < 0.7:
        merchant_id = f"M{rng.randint(1, 99999):05d}"
        merchant_cat = rng.choice(MERCHANT_CATS)

    if sender_raw is None:
        sender_raw = f"sender-{rng.randint(1, 100000)}"
    if receiver_raw is None:
        receiver_raw = f"receiver-{rng.randint(1, 100000)}"
    if device_raw is None:
        device_raw = f"device-{rng.randint(1, 100000)}"

    if amount_override is not None:
        amount = amount_override
    else:
        amount = log_normal_amount(rng, currency, config)

    return {
        "event_id": event_id,
        "event_time": _iso_utc(event_time),
        "ingest_time": _iso_utc(ingest_time),
        "sender_hash": hash_value(sender_raw, salt),
        "receiver_hash": hash_value(receiver_raw, salt),
        "channel": channel,
        "merchant_id": merchant_id,
        "merchant_cat": merchant_cat,
        "amount": amount,
        "currency": currency,
        "status": status,
        "failure_code": failure_code,
        "device_hash": hash_value(device_raw, salt),
        "province": rng.choice(PROVINCES),
    }


REQUIRED_FIELDS = (
    "event_id", "event_time", "ingest_time", "sender_hash", "receiver_hash",
    "channel", "merchant_id", "merchant_cat", "amount", "currency",
    "status", "failure_code", "device_hash", "province",
)


def validate_event(evt: dict[str, Any]) -> list[str]:
    """Validate an event against docs/data_dictionary.md. Empty list = valid."""
    errors: list[str] = []
    for field in REQUIRED_FIELDS:
        if field not in evt:
            errors.append(f"missing field: {field}")
    if "channel" in evt and evt["channel"] not in CHANNELS:
        errors.append(f"invalid channel: {evt['channel']}")
    if "currency" in evt and evt["currency"] not in CURRENCIES:
        errors.append(f"invalid currency: {evt['currency']}")
    if "status" in evt and evt["status"] not in STATUSES:
        errors.append(f"invalid status: {evt['status']}")
    if evt.get("merchant_cat") is not None and evt["merchant_cat"] not in MERCHANT_CATS:
        errors.append(f"invalid merchant_cat: {evt['merchant_cat']}")
    if evt.get("failure_code") is not None and evt["failure_code"] not in FAILURE_CODES:
        errors.append(f"invalid failure_code: {evt['failure_code']}")
    if evt.get("status") == "FAILED" and evt.get("failure_code") is None:
        errors.append("FAILED status requires failure_code")
    if evt.get("status") in ("SUCCESS", "REVERSED") and evt.get("failure_code") is not None:
        errors.append("failure_code must be null unless status is FAILED")
    amount = evt.get("amount")
    if not (isinstance(amount, (int, float)) and amount > 0):
        errors.append(f"amount must be > 0, got {amount}")
    for h in ("sender_hash", "receiver_hash", "device_hash"):
        val = evt.get(h, "")
        if not (isinstance(val, str) and len(val) == 64 and all(c in "0123456789abcdef" for c in val)):
            errors.append(f"{h} must be 64-char lowercase hex")
    return errors


if __name__ == "__main__":
    salt = get_salt()
    cfg = load_config()
    rng = random.Random(cfg.get("seed", 42))
    evt = build_event(rng, cfg, salt)
    logger.info(json.dumps(evt, indent=2))

    errors = validate_event(evt)
    assert not errors, f"schema errors: {errors}"
    logger.info("schema fields OK: %s", len(evt))
