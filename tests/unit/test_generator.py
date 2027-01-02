"""Unit tests for simulator/generator.py (Day 11 Task 1)."""
from __future__ import annotations

import random
import sys
from datetime import datetime, timedelta, timezone
from pathlib import Path

import pytest

ROOT = Path(__file__).resolve().parents[2]
sys.path.insert(0, str(ROOT / "simulator"))

from generator import build_event, get_salt, load_config, validate_event  # noqa: E402

START = datetime(2026, 12, 30, 12, 0, 0, tzinfo=timezone.utc)


@pytest.fixture()
def cfg_salt(monkeypatch):
    monkeypatch.setenv("HASH_SALT", "unit-test-salt")
    cfg = load_config(ROOT / "simulator" / "config.yaml")
    return cfg, get_salt()


def _run(cfg, salt, seed=42, n=50, outage=False):
    rng = random.Random(seed)
    return [
        build_event(
            rng, cfg, salt,
            event_time=START + timedelta(seconds=i / 200),
            deterministic=True,
            outage=outage,
        )
        for i in range(n)
    ]


def test_determinism_same_seed(cfg_salt):
    cfg, salt = cfg_salt
    assert _run(cfg, salt) == _run(cfg, salt)


def test_determinism_different_seed(cfg_salt):
    cfg, salt = cfg_salt
    assert _run(cfg, salt, seed=42) != _run(cfg, salt, seed=43)


def test_outage_determinism(cfg_salt):
    cfg, salt = cfg_salt
    assert _run(cfg, salt, outage=True) == _run(cfg, salt, outage=True)


def test_schema_validity(cfg_salt):
    cfg, salt = cfg_salt
    for evt in _run(cfg, salt, n=500):
        assert validate_event(evt) == [], validate_event(evt)
        assert len(evt) == 14


def test_failure_code_invariant(cfg_salt):
    cfg, salt = cfg_salt
    for evt in _run(cfg, salt, n=2000):
        assert (evt["status"] == "FAILED") == (evt["failure_code"] is not None)


def test_late_rate(cfg_salt):
    cfg, salt = cfg_salt
    n = 5000
    late = 0
    for evt in _run(cfg, salt, n=n):
        et = datetime.fromisoformat(evt["event_time"].replace("Z", "+00:00"))
        it = datetime.fromisoformat(evt["ingest_time"].replace("Z", "+00:00"))
        if (it - et).total_seconds() > 30:
            late += 1
    rate = late / n
    assert 0.01 <= rate <= 0.035, f"late rate {rate:.4f} outside expected band"


def test_validate_event_catches_bad(cfg_salt):
    cfg, salt = cfg_salt
    evt = _run(cfg, salt, n=1)[0]
    assert validate_event(evt) == []

    bad = dict(evt)
    bad.pop("event_id")
    assert any("event_id" in e for e in validate_event(bad))

    bad = dict(evt)
    bad["currency"] = "BTC"
    assert any("currency" in e for e in validate_event(bad))

    bad = dict(evt)
    bad["status"] = "FAILED"
    bad["failure_code"] = None
    assert any("failure_code" in e for e in validate_event(bad))

    bad = dict(evt)
    bad["amount"] = 0
    assert any("amount" in e for e in validate_event(bad))
