#!/usr/bin/env python3
"""Fetch Garmin recovery and performance metrics missing from the base export."""

from __future__ import annotations

import argparse
import json
import os
import statistics
from datetime import date, timedelta
from pathlib import Path
from typing import Any

from garmin_personal_api.api_keys import resolve_api_key
from garmin_personal_api.auth import PersonalApiAuthenticator
from garmin_personal_api.client import GarminPersonalApiClient


ROOT = Path(__file__).resolve().parents[1]


def args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--start-date", default=(date.today() - timedelta(days=90)).isoformat())
    parser.add_argument("--end-date", default=date.today().isoformat())
    parser.add_argument("--activities", type=Path, nargs="*")
    parser.add_argument("--output", type=Path)
    parser.add_argument("--token-cache", type=Path, default=ROOT / ".garmin-token.json")
    return parser.parse_args()


def load_run_ids(paths: list[Path] | None) -> list[int]:
    run_ids: set[int] = set()
    for path in paths or []:
        if not path.exists():
            continue
        payload = json.loads(path.read_text(encoding="utf-8"))
        rows = payload if isinstance(payload, list) else payload.get("activities", payload.get("data", []))
        run_ids.update(
            int(row["activityId"])
            for row in rows
            if (row.get("activityType") or row.get("activityTypeDTO") or {}).get("typeKey") in {"running", "street_running", "treadmill_running", "indoor_running"}
        )
    return sorted(run_ids)


def performance_condition_summary(details: Any) -> dict[str, Any] | None:
    if not isinstance(details, dict):
        return None
    indexes = {item.get("key"): item.get("metricsIndex") for item in details.get("metricDescriptors", [])}
    value_index = indexes.get("directPerformanceCondition")
    time_index = indexes.get("directTimestamp")
    if value_index is None:
        return None
    points = []
    for row in details.get("activityDetailMetrics", []):
        metrics = row.get("metrics", [])
        if value_index < len(metrics) and metrics[value_index] is not None:
            points.append({
                "timestamp": metrics[time_index] if time_index is not None and time_index < len(metrics) else None,
                "value": metrics[value_index],
            })
    if not points:
        return None
    # Garmin repeats the integer condition between recalculations; retain only changes.
    changes = [points[0]]
    for point in points[1:]:
        if point["value"] != changes[-1]["value"]:
            changes.append(point)
    return {
        "first": points[0]["value"],
        "last": points[-1]["value"],
        "average": round(statistics.mean(point["value"] for point in points), 1),
        "min": min(point["value"] for point in points),
        "max": max(point["value"] for point in points),
        "changes": changes,
    }


def main() -> None:
    options = args()
    output = options.output or ROOT / "data" / "raw" / f"performance-metrics-{options.start_date}_{options.end_date}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    api_key = resolve_api_key(os.environ.get("GARMIN_PERSONAL_API_KEY"))
    with PersonalApiAuthenticator(bearer_token_cache_file=options.token_cache) as auth:
        token = auth.obtain_token(api_key)
    previous: dict[str, Any] = {}
    if output.exists():
        try:
            previous = json.loads(output.read_text(encoding="utf-8"))
        except (json.JSONDecodeError, OSError):
            pass
    result: dict[str, Any] = {
        "startDate": options.start_date,
        "endDate": options.end_date,
        "hrv": previous.get("hrv"),
        "vo2Max": previous.get("vo2Max"),
        "performanceCondition": previous.get("performanceCondition") or {},
        "errors": {},
    }
    with GarminPersonalApiClient(token.access_token) as client:
        requests = {
            "hrv": lambda: client.get_daily_hrv_summaries(options.start_date, options.end_date),
            "vo2Max": lambda: client.get(
                f"/metrics-service/metrics/maxmet/daily/{options.start_date}/{options.end_date}"
            ),
        }
        for name, request in requests.items():
            try:
                result[name] = request()
            except Exception as exc:  # Preserve partial data when an optional metric is unavailable.
                result["errors"][name] = str(exc)
        activity_paths = options.activities
        if activity_paths is None:
            raw = ROOT / "data" / "raw"
            activity_paths = [*raw.glob("activities-*.json"), *raw.glob("today-*.json")]
        for activity_id in load_run_ids(activity_paths):
            try:
                details = client.get(
                    f"/activity-service/activity/{activity_id}/details",
                    params={"maxChartSize": 2000, "maxPolylineSize": 4000},
                )
                summary = performance_condition_summary(details)
                if summary:
                    result["performanceCondition"][str(activity_id)] = summary
            except Exception as exc:
                result["errors"][f"performanceCondition.{activity_id}"] = str(exc)
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
