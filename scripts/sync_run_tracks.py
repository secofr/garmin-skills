#!/usr/bin/env python3
"""Fetch running activities and their Garmin GPS polylines for a date range."""

from __future__ import annotations

import argparse
import json
import os
import io
import zipfile
from pathlib import Path
from typing import Any

from garmin_personal_api.api_keys import resolve_api_key
from garmin_personal_api.auth import PersonalApiAuthenticator
from garmin_personal_api.client import GarminPersonalApiClient
from fitparse import FitFile


ROOT = Path(__file__).resolve().parents[1]
RUN_TYPES = {"running", "street_running", "trail_running", "treadmill_running", "indoor_running"}


def arguments() -> argparse.Namespace:
    parser = argparse.ArgumentParser()
    parser.add_argument("--start-date", required=True)
    parser.add_argument("--end-date", required=True)
    parser.add_argument("--token-cache", type=Path, default=ROOT / ".garmin-token.json")
    parser.add_argument("--output", type=Path)
    return parser.parse_args()


def route_from_fit(archive: bytes) -> list[dict[str, float]]:
    route: list[dict[str, float]] = []
    with zipfile.ZipFile(io.BytesIO(archive)) as bundle:
        fit_names = [name for name in bundle.namelist() if name.lower().endswith(".fit")]
        if not fit_names:
            return route
        fit = FitFile(io.BytesIO(bundle.read(fit_names[0])))
    for record in fit.get_messages("record"):
        values = record.get_values()
        lat = values.get("position_lat")
        lon = values.get("position_long")
        if lat is not None and lon is not None:
            route.append({"lat": float(lat) * 180 / 2**31, "lon": float(lon) * 180 / 2**31})
    return route


def main() -> None:
    args = arguments()
    output = args.output or ROOT / "data" / "raw" / f"run-tracks-{args.start_date}_{args.end_date}.json"
    output.parent.mkdir(parents=True, exist_ok=True)
    api_key = resolve_api_key(os.environ.get("GARMIN_PERSONAL_API_KEY"))
    with PersonalApiAuthenticator(bearer_token_cache_file=args.token_cache) as auth:
        token = auth.obtain_token(api_key)

    with GarminPersonalApiClient(token.access_token) as client:
        rows = client.search_activities(
            start_date=args.start_date,
            end_date=args.end_date,
            activity_type="running",
            limit=200,
        )
        activities = []
        errors: dict[str, str] = {}
        archive_dir = ROOT / "data" / "raw" / f"run-fit-{args.start_date}_{args.end_date}"
        archive_dir.mkdir(parents=True, exist_ok=True)
        for index, row in enumerate(rows, 1):
            type_key = (row.get("activityType") or {}).get("typeKey")
            if type_key not in RUN_TYPES:
                continue
            activity_id = int(row["activityId"])
            route: list[dict[str, float]] = []
            try:
                archive_path = archive_dir / f"{activity_id}.zip"
                archive = archive_path.read_bytes() if archive_path.exists() else client.download_activity(activity_id)
                if not archive_path.exists():
                    archive_path.write_bytes(archive)
                route = route_from_fit(archive)
            except Exception as exc:
                errors[str(activity_id)] = str(exc)
            activities.append(
                {
                    "activityId": activity_id,
                    "activityName": row.get("activityName"),
                    "activityType": type_key,
                    "startTimeLocal": row.get("startTimeLocal"),
                    "distanceM": row.get("distance"),
                    "durationSeconds": row.get("duration"),
                    "locationName": row.get("locationName"),
                    "route": route,
                }
            )
            print(f"Fetched {index}/{len(rows)}: {activity_id} ({len(route)} GPS points)", flush=True)

    payload = {
        "startDate": args.start_date,
        "endDate": args.end_date,
        "activityCount": len(activities),
        "gpsActivityCount": sum(bool(item["route"]) for item in activities),
        "activities": sorted(activities, key=lambda item: item.get("startTimeLocal") or ""),
        "errors": errors,
    }
    output.write_text(json.dumps(payload, ensure_ascii=False, indent=2), encoding="utf-8")
    print(output)


if __name__ == "__main__":
    main()
