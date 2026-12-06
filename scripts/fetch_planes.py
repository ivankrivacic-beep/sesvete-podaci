#!/usr/bin/env python3
"""Snimka zrakoplova u krugu od 25 km oko kuće -> out/planes.json.

Koordinate dolaze iz tajni HOME_LAT i HOME_LON. Pokušava redom tri javna
izvora (adsb.fi, adsb.lol, airplanes.live). Ovo je SNIMKA, ne prikaz uživo:
GitHub Actions ne radi češće od svakih 5 minuta.
"""
import json
import math
import os
import urllib.request
from datetime import datetime, timezone
from pathlib import Path

OUT = Path("out/planes.json")
RADIUS_KM = 25
NM = 15  # malo veći upit od 25 km (13,5 nm), pa se točno filtrira ispod


def haversine(lat1, lon1, lat2, lon2):
    p1, p2 = math.radians(lat1), math.radians(lat2)
    dphi, dl = p2 - p1, math.radians(lon2 - lon1)
    a = math.sin(dphi / 2) ** 2 + math.cos(p1) * math.cos(p2) * math.sin(dl / 2) ** 2
    return 2 * 6371.0088 * math.asin(math.sqrt(a))


def bearing(lat1, lon1, lat2, lon2):
    p1, p2, dl = math.radians(lat1), math.radians(lat2), math.radians(lon2 - lon1)
    y = math.sin(dl) * math.cos(p2)
    x = math.cos(p1) * math.sin(p2) - math.sin(p1) * math.cos(p2) * math.cos(dl)
    return (math.degrees(math.atan2(y, x)) + 360) % 360


def fetch(url):
    req = urllib.request.Request(url, headers={"User-Agent": "sesvete-planes/1.0"})
    with urllib.request.urlopen(req, timeout=20) as resp:
        return json.loads(resp.read().decode("utf-8"))


def main():
    lat, lon = float(os.environ["HOME_LAT"]), float(os.environ["HOME_LON"])
    sources = [
        ("adsb.fi", f"https://opendata.adsb.fi/api/v2/lat/{lat}/lon/{lon}/dist/{NM}"),
        ("adsb.lol", f"https://api.adsb.lol/v2/point/{lat}/{lon}/{NM}"),
        ("airplanes.live", f"https://api.airplanes.live/v2/point/{lat}/{lon}/{NM}"),
    ]
    data, used, errors = None, None, []
    for name, url in sources:
        try:
            data = fetch(url)
            used = name
            break
        except Exception as e:  # noqa: BLE001
            errors.append(f"{name}: {e}")
            print("Izvor nije uspio:", name, e)
    if data is None:
        raise SystemExit("Nijedan izvor nije dostupan: " + "; ".join(errors))

    aircraft = []
    for a in data.get("ac") or data.get("aircraft") or []:
        if a.get("lat") is None or a.get("lon") is None:
            continue
        d = haversine(lat, lon, a["lat"], a["lon"])
        if d > RADIUS_KM:
            continue
        alt = a.get("alt_baro")
        aircraft.append({
            "hex": a.get("hex"),
            "flight": (a.get("flight") or "").strip(),
            "type": a.get("t") or "",
            "reg": a.get("r") or "",
            "alt_ft": None if alt in (None, "ground") else alt,
            "ground": alt == "ground",
            "gs_kt": a.get("gs"),
            "track": a.get("track"),
            "vrate": a.get("baro_rate"),
            "lat": round(a["lat"], 4),
            "lon": round(a["lon"], 4),
            "dist_km": round(d, 1),
            "bearing": round(bearing(lat, lon, a["lat"], a["lon"])),
        })
    aircraft.sort(key=lambda x: x["dist_km"])

    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": used,
        "radius_km": RADIUS_KM,
        "aircraft": aircraft,
    }, ensure_ascii=False, indent=1) + "\n")
    print(f"Zapisano {len(aircraft)} zrakoplova ({used}).")


if __name__ == "__main__":
    main()
