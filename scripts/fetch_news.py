#!/usr/bin/env python3
"""Naslovi iz Sesveta -> out/news.json.

Čitaju se službeni RSS kanali (Sesvete Danas, Centar za kulturu Sesvete). Uzimaju se samo naslov,
poveznica i datum, nikad tekst članka; ploča vodi čitatelja na izvornu stranicu.
Prije čitanja provjerava se robots.txt; ako izvor ne dopušta čitanje, preskače se.
"""
import json, sys
import xml.etree.ElementTree as ET
from datetime import datetime, timezone
from email.utils import parsedate_to_datetime
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser
from urllib.error import HTTPError

OUT = Path("out/news.json")
UA = "Mozilla/5.0 (compatible; SesvetePloca/1.0)"
SOURCES = [  # (naziv, adresa kanala, najviše naslova)
    ("Sesvete Danas", "https://www.sesvete-danas.hr/rss", 8),
    ("Centar za kulturu", "https://ns-sesvete.hr/feed", 4),
]


def allowed(url):
    root = "/".join(url.split("/")[:3])
    try:
        txt = urlopen(Request(root + "/robots.txt", headers={"User-Agent": UA}), timeout=20).read().decode("utf-8", "replace")
    except HTTPError as e:
        return e.code == 404            # nema robots.txt: nema ograničenja
    except Exception:
        return False                    # ne znamo pravila: ne čitamo
    rp = RobotFileParser(); rp.parse(txt.splitlines())
    return rp.can_fetch(UA, url)


def parse(xml_bytes, source, limit):
    items = []
    for it in ET.fromstring(xml_bytes).iter("item"):
        title, link = (it.findtext("title") or "").strip(), (it.findtext("link") or "").strip()
        if not title or not link.startswith("http"):
            continue
        try:
            when = parsedate_to_datetime(it.findtext("pubDate")).astimezone(timezone.utc).isoformat()
        except Exception:
            when = None
        items.append({"source": source, "title": title, "url": link, "date": when})
    items.sort(key=lambda x: x["date"] or "", reverse=True)
    return items[:limit]


def main():
    items, errors = [], []
    for name, url, limit in SOURCES:
        try:
            if not allowed(url):
                errors.append(f"{name}: robots.txt ne dopušta čitanje")
                continue
            items += parse(urlopen(Request(url, headers={"User-Agent": UA}), timeout=30).read(), name, limit)
        except Exception as e:
            errors.append(f"{name}: {e}")
    if not items:
        sys.exit("Nema naslova: " + "; ".join(errors))
    items.sort(key=lambda x: x["date"] or "", reverse=True)
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"updated": datetime.now(timezone.utc).isoformat(), "items": items, "errors": errors},
                              ensure_ascii=False, indent=1))
    print("Naslova:", len(items), "| greške:", errors)


if __name__ == "__main__":
    main()
