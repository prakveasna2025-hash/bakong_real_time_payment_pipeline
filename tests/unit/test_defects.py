"""Unit tests for simulator/defects.py (Day 11 Task 1)."""
from __future__ import annotations

import json
import random
import sys
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "simulator"))

from defects import (  # noqa: E402
    MALFORMED_VARIANTS,
    corrupt_value,
    roll_duplicate_count,
    roll_malformed,
)


def test_duplicate_rate():
    rng = random.Random(123)
    n = 20000
    dups = sum(1 for _ in range(n) if roll_duplicate_count(rng, 0.01) == 2)
    rate = dups / n
    assert 0.006 <= rate <= 0.015, rate


def test_malformed_rate():
    rng = random.Random(123)
    n = 20000
    bad = sum(1 for _ in range(n) if roll_malformed(rng, 0.005))
    rate = bad / n
    assert 0.002 <= rate <= 0.009, rate


def test_zero_rates():
    rng = random.Random(1)
    assert all(roll_duplicate_count(rng, 0.0) == 1 for _ in range(100))
    assert not any(roll_malformed(rng, 0.0) for _ in range(100))


def test_corrupt_truncated():
    evt = {"event_id": "e1", "amount": 1000, "currency": "KHR"}
    value = corrupt_value(evt, "truncated")
    with pytest.raises(json.JSONDecodeError):
        json.loads(value)


def test_corrupt_missing_field():
    evt = {"event_id": "e1", "amount": 1000, "currency": "KHR"}
    out = json.loads(corrupt_value(evt, "missing_field"))
    assert "event_id" not in out


def test_corrupt_bad_enum():
    evt = {"event_id": "e1", "amount": 1000, "currency": "KHR"}
    out = json.loads(corrupt_value(evt, "bad_enum"))
    assert out["currency"] == "BTC"


def test_all_variants_produce_bytes():
    evt = {"event_id": "e1", "amount": 1000, "currency": "KHR"}
    for variant in MALFORMED_VARIANTS:
        assert isinstance(corrupt_value(evt, variant), bytes)


def test_unknown_variant_raises():
    with pytest.raises(ValueError):
        corrupt_value({"event_id": "e1"}, "nope")
