#!/usr/bin/env python3
"""Fetch a comprehensive Garmin snapshot for one calendar day."""

from __future__ import annotations

import argparse
import json
import os
from datetime import date
from pathlib import Path
from typing import Any, Callable

from garmin_personal_api.api_keys import resolve_api_key
from garmin_personal_api.auth import PersonalApiAuthenticator
from garmin_personal_api.client import GarminPersonalApiClient

ROOT = Path(__file__).resolve().parents[1]


def parse_args() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--date", default=date.today().isoformat())
    parser.add_argument("--output", type=Path)
    parser.add_argument("--token-cache", type=Path, default=ROOT / ".garmin-token.json")
    return parser.parse_args()


def route_from_details(details: Any) -> list[dict[str, float]]:
    if not isinstance(details, dict):
        return []
    polyline = (details.get("geoPolylineDTO") or {}).get("polyline") or []
    route = []
    for point in polyline:
        lat = point.get("lat") if isinstance(point, dict) else None
        lon = point.get("lon") if isinstance(point, dict) else None
        if lat is None and isinstance(point, dict):
            lat = point.get("latitude")
            lon = point.get("longitude")
        if lat is not None and lon is not None:
            route.append({"lat": float(lat), "lon": float(lon)})
    return route


def main() -> None:
    options = parse_args()
    output = options.output or ROOT / "data" / "raw" / f"today-{options.date}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    api_key = resolve_api_key(os.environ.get("GARMIN_PERSONAL_API_KEY"))
    with PersonalApiAuthenticator(bearer_token_cache_file=options.token_cache) as auth:
        token = auth.obtain_token(api_key)
    result: dict[str, Any] = {"calendarDate": options.date, "errors": {}}
    with GarminPersonalApiClient(token.access_token) as client:
        reads: dict[str, Callable[[], Any]] = {
            "dailySummary": lambda: client.get_daily_summaries(options.date, options.date),
            "sleep": lambda: client.get_daily_sleep(options.date),
            "sleepSummary": lambda: client.get_daily_sleep_summaries(options.date, options.date),
            "bodyBattery": lambda: client.get_daily_body_battery(options.date, options.date, chunks=24),
            "heartRate": lambda: client.get_daily_heart_rate(options.date),
            "hrv": lambda: client.get_daily_hrv(options.date),
            "stress": lambda: client.get_daily_stress(options.date, options.date),
            "steps": lambda: client.get_daily_steps(options.date, options.date),
            "hydration": lambda: client.get_daily_hydration(options.date, options.date),
            "spo2": lambda: client.get_daily_spo2(options.date),
            "wellnessActivities": lambda: client.get_wellness_activity_summaries(options.date, options.date),
            "fitnessAge": lambda: client.get_fitness_age(options.date),
            "weight": lambda: client.get_weight_measurements(options.date, options.date),
            "weightGoal": lambda: client.get_effective_weight_goals(options.date, options.date),
            "heartRateZones": client.get_heart_rate_zones,
            "profileSettings": client.get_user_profile_settings,
            "activities": lambda: client.search_activities(start_date=options.date, end_date=options.date, limit=100),
            "vo2Max": lambda: client.get(f"/metrics-service/metrics/maxmet/daily/{options.date}/{options.date}"),
        }
        for key, read in reads.items():
            try:
                result[key] = read()
            except Exception as exc:
                result[key] = None
                result["errors"][key] = str(exc)
        activity_details = []
        for activity in result.get("activities") or []:
            activity_id = activity.get("activityId")
            item: dict[str, Any] = {"activityId": activity_id, "summary": activity}
            try:
                item["activity"] = client.get_activity(activity_id)
            except Exception as exc:
                result["errors"][f"activity.{activity_id}"] = str(exc)
            try:
                details = client.get(
                    f"/activity-service/activity/{activity_id}/details",
                    params={"maxChartSize": 4000, "maxPolylineSize": 4000},
                )
                item["route"] = route_from_details(details)
                item["measurementCount"] = (details or {}).get("measurementCount")
            except Exception as exc:
                item["route"] = []
                result["errors"][f"route.{activity_id}"] = str(exc)
            activity_details.append(item)
        result["activityDetails"] = activity_details
    output.write_text(json.dumps(result, ensure_ascii=False, indent=2), encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
