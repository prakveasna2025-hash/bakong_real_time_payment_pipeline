"""Ground-truth writer for injected fraud cases (Day 10 Task 2).

Format: JSON Lines. First line is a run_meta header; each following line is one
fraud_case record (one per injected scenario) for later precision/recall checks.
"""
from __future__ import annotations

import json
from pathlib import Path
from typing import Any


class GroundTruthWriter:
    def __init__(self, path: str | Path, run_meta: dict[str, Any]) -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self._fh = open(self.path, "w", encoding="utf-8")
        self._fh.write(json.dumps({"record_type": "run_meta", **run_meta}) + "\n")
        self._fh.flush()

    def record(self, meta: dict[str, Any], slot: int) -> None:
        self._fh.write(json.dumps({"record_type": "fraud_case", "slot": slot, **meta}) + "\n")
        self._fh.flush()

    def close(self) -> None:
        self._fh.close()
