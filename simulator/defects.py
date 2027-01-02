"""Defect injection helpers for payments.raw (Day 11 Task 1).

Pure functions used by the publisher and unit tests:
- corrupt_value: produce a malformed payload variant
- roll_malformed / roll_duplicate_count: seeded probability rolls
"""
from __future__ import annotations

import json
import random
from typing import Any

MALFORMED_VARIANTS = ("truncated", "missing_field", "bad_enum")


def corrupt_value(evt: dict[str, Any], variant: str) -> bytes:
    if variant == "truncated":
        raw = json.dumps(evt).encode("utf-8")
        return raw[: len(raw) // 2]
    if variant == "missing_field":
        bad = dict(evt)
        bad.pop("event_id", None)
        return json.dumps(bad).encode("utf-8")
    if variant == "bad_enum":
        bad = dict(evt)
        bad["currency"] = "BTC"
        return json.dumps(bad).encode("utf-8")
    raise ValueError(f"unknown malformed variant: {variant}")


def roll_malformed(rng: random.Random, malformed_rate: float) -> bool:
    return malformed_rate > 0 and rng.random() < malformed_rate


def roll_duplicate_count(rng: random.Random, duplicate_rate: float) -> int:
    return 2 if (duplicate_rate > 0 and rng.random() < duplicate_rate) else 1
