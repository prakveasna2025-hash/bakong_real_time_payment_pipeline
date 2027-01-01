"""Daily manifest of unique valid events emitted per day (Day 10 Task 3).

Used later for reconciliation (plan §7.2): compare the manifest's
unique_valid_events for a date against the clean.payments count for that date.

Date boundary: local timezone from config (Asia/Phnom_Penh), matching the plan's
daily_reconciliation schedule (01:00 Asia/Phnom_Penh for previous day). Later
reconciliation SQL must use (event_time AT TIME ZONE 'Asia/Phnom_Penh')::date.

Definition:
- valid  = schema-valid (not malformed)
- unique = deduplicated by event_id
"""
from __future__ import annotations

import json
from datetime import datetime, timezone
from pathlib import Path
from typing import Any
from zoneinfo import ZoneInfo


def local_date(iso_utc: str, tz: ZoneInfo) -> str:
    dt = datetime.fromisoformat(iso_utc.replace("Z", "+00:00"))
    return dt.astimezone(tz).strftime("%Y-%m-%d")


class DailyManifest:
    def __init__(self, path: str | Path, timezone_name: str = "Asia/Phnom_Penh") -> None:
        self.path = Path(path)
        self.path.parent.mkdir(parents=True, exist_ok=True)
        self.timezone_name = timezone_name
        self.tz = ZoneInfo(timezone_name)
        self._days: dict[str, dict[str, Any]] = {}
        self._seen: dict[str, set[str]] = {}

    def record(
        self,
        event_id: str,
        event_time: str,
        *,
        valid: bool,
        wire_count: int,
        duplicates: int,
        malformed: bool,
    ) -> None:
        d = local_date(event_time, self.tz)
        rec = self._days.setdefault(d, {
            "date": d,
            "unique_valid_events": 0,
            "wire_messages": 0,
            "duplicates": 0,
            "malformed": 0,
        })
        rec["wire_messages"] += wire_count
        rec["duplicates"] += duplicates
        rec["malformed"] += int(malformed)
        if valid:
            self._seen.setdefault(d, set()).add(event_id)

    def close(self, run_meta: dict[str, Any] | None = None) -> list[dict[str, Any]]:
        out: list[dict[str, Any]] = []
        with open(self.path, "a", encoding="utf-8") as fh:
            for d in sorted(self._days):
                rec = dict(self._days[d])
                rec["unique_valid_events"] = len(self._seen.get(d, set()))
                rec["record_type"] = "daily_manifest"
                rec["timezone"] = self.timezone_name
                rec["generated_at"] = datetime.now(timezone.utc).isoformat()
                if run_meta:
                    rec["run_meta"] = run_meta
                fh.write(json.dumps(rec) + "\n")
                out.append(rec)
        return out
