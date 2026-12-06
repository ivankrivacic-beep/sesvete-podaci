#!/usr/bin/env python3
"""Vremenska upozorenja za zagrebačku regiju (Meteoalarm / DHMZ) -> out/alerts.json.

Izvor je Meteoalarm Atom feed za Hrvatsku. Uzimaju se aktivna upozorenja za
područje čiji naziv sadrži "Zagreb". Samo prikaz službenih upozorenja.
"""
import json, re, sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

FEED = "https://feeds.meteoalarm.org/feeds/meteoalarm-legacy-atom-croatia"
AREA = "zagreb"          # dio naziva područja koje pratimo (promijenite po potrebi)
OUT = Path("out/alerts.json")
NS = {"a": "http://www.w3.org/2005/Atom", "cap": "urn:oasis:names:tc:emergency:cap:1.2"}

LEVELS = {"yellow": ("Žuto", 1), "orange": ("Narančasto", 2), "red": ("Crveno", 3)}
TYPES = [  # (ključ u engleskom nazivu, hrvatski naziv)
    ("thunderstorm", "grmljavinsko nevrijeme"), ("rain", "kiša"), ("wind", "jak vjetar"),
    ("snow", "snijeg i poledica"), ("ice", "snijeg i poledica"), ("fog", "magla"),
    ("high temperature", "visoka temperatura"), ("low temperature", "niska temperatura"),
    ("coastal", "obalni događaj"), ("forest", "opasnost od požara"), ("flood", "poplave"),
    ("avalanche", "lavine"),
]


def parse_time(s):
    return datetime.fromisoformat(s.replace("Z", "+00:00")) if s else None


def parse(xml_bytes, now=None):
    now = now or datetime.now(timezone.utc)
    root = ET.fromstring(xml_bytes)
    areas, alerts, seen = set(), [], {}
    for e in root.findall("a:entry", NS):
        area = (e.findtext("cap:areaDesc", "", NS) or "").strip()
        areas.add(area)
        if AREA not in area.lower():
            continue
        if (e.findtext("cap:status", "", NS) or "") != "Actual":
            continue
        event = (e.findtext("cap:event", "", NS) or "").strip()
        expires = parse_time(e.findtext("cap:expires", "", NS))
        onset = parse_time(e.findtext("cap:onset", "", NS))
        if expires and expires < now:
            continue
        low = event.lower()
        lvl = next((k for k in LEVELS if low.startswith(k)), None)
        if not lvl:
            continue
        kind = next((hr for k, hr in TYPES if k in low), event)
        key = (lvl, event, onset, expires)
        if key in seen:                      # isto upozorenje stiže za više područja/šifri
            seen[key]["areas"].append(area) if area not in seen[key]["areas"] else None
            continue
        alerts.append({"areas": [area], "event": event, "level": lvl, "level_hr": LEVELS[lvl][0],
                       "rank": LEVELS[lvl][1], "type": kind,
                       "onset": onset.isoformat() if onset else None,
                       "expires": expires.isoformat() if expires else None})
        seen[key] = alerts[-1]
    alerts.sort(key=lambda a: (-a["rank"], a["onset"] or ""))
    return {"updated": now.isoformat(), "feed_updated": root.findtext("a:updated", "", NS),
            "alerts": alerts, "areas_seen": sorted(areas)}


def main():
    raw = urlopen(Request(FEED, headers={"User-Agent": "Mozilla/5.0"}), timeout=40).read()
    out = parse(raw)
    if not out["areas_seen"]:
        sys.exit("Feed je prazan ili neočekivanog oblika")
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("Aktivnih upozorenja:", len(out["alerts"]), "| područja u feedu:", len(out["areas_seen"]))


if __name__ == "__main__":
    main()
