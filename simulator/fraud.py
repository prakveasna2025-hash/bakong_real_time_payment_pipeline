"""Fraud injection scenarios for payments.raw (Day 10 Task 1).

Plan §5.2 scenarios:
- velocity_burst: one sender, 8+ payments within 60 seconds
- large_amount: single payment above 10x sender's typical amount
- new_device_large_transfer: new device + high-value transfer within 10 minutes

Each scenario returns (events, meta) where meta describes the injected case for
the ground-truth file (Task 2).
"""
from __future__ import annotations

import random
from datetime import datetime, timedelta, timezone
from typing import Any

from generator import CURRENCIES, build_event

FRAUD_SCENARIOS = ("velocity_burst", "large_amount", "new_device_large_transfer")

# 12x median > 10x threshold (R2_LARGE_AMOUNT, R3_NEW_DEVICE_LARGE)
LARGE_AMOUNT_MULTIPLIER = 12.0


def _currency_median(config: dict[str, Any], currency: str) -> float:
    params = config["amount_khr"] if currency == "KHR" else config["amount_usd"]
    return float(params["median"])


def _pick_currency(rng: random.Random, config: dict[str, Any]) -> str:
    cm = config["currency_mix"]
    return rng.choices(CURRENCIES, weights=[cm["KHR"], cm["USD"]])[0]


def _unique_token(rng: random.Random) -> str:
    return f"{rng.getrandbits(32):08x}"


def inject_velocity_burst(
    rng: random.Random,
    config: dict[str, Any],
    salt: str,
    base_time: datetime,
    n_events: int = 8,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """One sender, n_events SUCCESS payments within 60 s (R1_VELOCITY)."""
    token = _unique_token(rng)
    sender_raw = f"sender-vb-{token}"
    events: list[dict[str, Any]] = []
    for i in range(n_events):
        offset = 55 - i * 6  # 55, 49, ..., 13 s before base_time -> span 42 s < 60 s
        evt_time = base_time - timedelta(seconds=offset)
        evt = build_event(
            rng, config, salt,
            event_time=evt_time,
            deterministic=True,
            outage=False,
            sender_raw=sender_raw,
            receiver_raw=f"receiver-vb-{token}-{i}",
            status_override="SUCCESS",
            skip_late=True,
        )
        events.append(evt)
    meta = {
        "scenario": "velocity_burst",
        "sender_hash": events[0]["sender_hash"],
        "event_ids": [e["event_id"] for e in events],
        "n_events": n_events,
        "base_time": base_time.astimezone(timezone.utc).isoformat(),
    }
    return events, meta


def inject_large_amount(
    rng: random.Random,
    config: dict[str, Any],
    salt: str,
    base_time: datetime,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """Single payment above 10x currency median (R2_LARGE_AMOUNT)."""
    token = _unique_token(rng)
    currency = _pick_currency(rng, config)
    median = _currency_median(config, currency)
    amount = round(median * LARGE_AMOUNT_MULTIPLIER, 2)
    evt = build_event(
        rng, config, salt,
        event_time=base_time,
        deterministic=True,
        outage=False,
        sender_raw=f"sender-la-{token}",
        receiver_raw=f"receiver-la-{token}",
        currency_override=currency,
        amount_override=amount,
        status_override="SUCCESS",
        skip_late=True,
    )
    meta = {
        "scenario": "large_amount",
        "event_ids": [evt["event_id"]],
        "amount": amount,
        "currency": currency,
        "currency_median": median,
        "multiplier": LARGE_AMOUNT_MULTIPLIER,
        "base_time": base_time.astimezone(timezone.utc).isoformat(),
    }
    return [evt], meta


def inject_new_device_large_transfer(
    rng: random.Random,
    config: dict[str, Any],
    salt: str,
    base_time: datetime,
) -> tuple[list[dict[str, Any]], dict[str, Any]]:
    """New device + high-value event within 10 min of first sight (R3_NEW_DEVICE_LARGE)."""
    token = _unique_token(rng)
    sender_raw = f"sender-nd-{token}"
    device_raw = f"device-fraud-{token}"  # guaranteed unseen before
    currency = _pick_currency(rng, config)
    median = _currency_median(config, currency)
    high_amount = round(median * LARGE_AMOUNT_MULTIPLIER, 2)

    evt1 = build_event(
        rng, config, salt,
        event_time=base_time - timedelta(minutes=5),
        deterministic=True,
        outage=False,
        sender_raw=sender_raw,
        receiver_raw=f"receiver-nd-{token}-1",
        device_raw=device_raw,
        currency_override=currency,
        status_override="SUCCESS",
        skip_late=True,
    )
    evt2 = build_event(
        rng, config, salt,
        event_time=base_time - timedelta(minutes=2),
        deterministic=True,
        outage=False,
        sender_raw=sender_raw,
        receiver_raw=f"receiver-nd-{token}-2",
        device_raw=device_raw,
        currency_override=currency,
        amount_override=high_amount,
        status_override="SUCCESS",
        skip_late=True,
    )
    meta = {
        "scenario": "new_device_large_transfer",
        "sender_hash": evt1["sender_hash"],
        "device_hash": evt1["device_hash"],
        "event_ids": [evt1["event_id"], evt2["event_id"]],
        "amount": high_amount,
        "currency": currency,
        "currency_median": median,
        "multiplier": LARGE_AMOUNT_MULTIPLIER,
        "first_event_time": evt1["event_time"],
        "second_event_time": evt2["event_time"],
        "base_time": base_time.astimezone(timezone.utc).isoformat(),
    }
    return [evt1, evt2], meta


def maybe_inject(
    rng: random.Random,
    config: dict[str, Any],
    salt: str,
    base_time: datetime,
    fraud_rate: float | None = None,
) -> tuple[list[dict[str, Any]], dict[str, Any]] | None:
    """Roll fraud_rate once; if triggered pick a scenario and return (events, meta)."""
    if fraud_rate is None:
        fraud_rate = float(config.get("fraud_rate", 0.0))
    if fraud_rate <= 0 or rng.random() >= fraud_rate:
        return None
    name = rng.choice(FRAUD_SCENARIOS)
    if name == "velocity_burst":
        return inject_velocity_burst(rng, config, salt, base_time)
    if name == "large_amount":
        return inject_large_amount(rng, config, salt, base_time)
    return inject_new_device_large_transfer(rng, config, salt, base_time)
