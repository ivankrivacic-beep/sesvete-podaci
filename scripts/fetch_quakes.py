#!/usr/bin/env python3
"""Dohvaća potrese s EMSC-a i sprema one u krugu od 50 km u out/quakes.json.

Koordinate se čitaju iz tajni HOME_LAT i HOME_LON (GitHub Actions secrets),
pa ne završavaju u javnom repozitoriju. Datoteku zatim objavljuje scripts/publish.sh
na granu "data".
"""
import json
import math
import os
import urllib.request
from datetime import datetime, timedelta, timezone
from pathlib import Path

OUT = Path("out/quakes.json")
RADIUS_KM = 50
MIN_MAG = 2.5
DAYS = 365


def haversine(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(a))


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "sesvete-quakes/1.0"})
    with urllib.request.urlopen(req, timeout=30) as resp:
        return resp.read().decode("utf-8")


def main():
    lat, lon = float(os.environ["HOME_LAT"]), float(os.environ["HOME_LON"])
    now = datetime.now(timezone.utc)
    start = (now - timedelta(days=DAYS)).strftime("%Y-%m-%d")
    url = (
        "https://www.seismicportal.eu/fdsnws/event/1/query?format=json"
        f"&lat={lat}&lon={lon}&maxradius=0.5&minmag={MIN_MAG}"
        f"&orderby=time&limit=200&start={start}"
    )
    features = json.loads(fetch(url))["features"]

    events = []
    for f in features:
        p = f["properties"]
        if p["mag"] >= MIN_MAG and haversine(lat, lon, p["lat"], p["lon"]) <= RADIUS_KM:
            events.append({
                "mag": p["mag"],
                "time": p["time"],
                "lat": round(p["lat"], 4),
                "lon": round(p["lon"], 4),
                "depth": abs(p["depth"]),
                "place": p.get("flynn_region", ""),
            })
    events.sort(key=lambda e: e["time"], reverse=True)

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "updated": now.isoformat(timespec="seconds"),
        "source": "EMSC",
        "radius_km": RADIUS_KM,
        "min_mag": MIN_MAG,
        "events": events,
    }, ensure_ascii=False, indent=1) + "\n")
    print(f"Zapisano {len(events)} potresa.")


if __name__ == "__main__":
    main()
