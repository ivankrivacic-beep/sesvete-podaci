#!/usr/bin/env python3
"""Vodostaji Save kod Zagreba (Hrvatske vode, vodostaji.voda.hr) -> out/sava.json.

Izvor vraća JSON sa zadnjim očitanjem svih postaja. Ovdje se uzimaju postaje na
Savi uz Zagreb, a za Zagreb se čuva i kratka povijest (zadnjih ~48 očitanja)
da se može izračunati trend. Samo prikaz podataka.
"""
import json, re, sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

SRC = "https://vodostaji.voda.hr/Mapa/DohvatiPostajeZaMapu"
PREV = "https://raw.githubusercontent.com/ivankrivacic-beep/sesvete-podaci/data/sava.json"
OUT = Path("out/sava.json")
NAMES = ["Sava - Podsused", "Sava - Preljev Jankomir", "Sava - Zagreb", "Sava - Rugvica"]
MAIN = "Sava - Zagreb"
HDR = {"User-Agent": "Mozilla/5.0", "X-Requested-With": "XMLHttpRequest",
       "Content-Type": "application/json; charset=utf-8", "Accept": "application/json"}


def fetch():
    last = None
    for method in ("POST", "GET"):
        try:
            req = Request(SRC, data=b"{}" if method == "POST" else None, headers=HDR, method=method)
            return json.loads(urlopen(req, timeout=30).read().decode("utf-8"))
        except Exception as e:
            last = e
    raise last


def ms(s):
    m = re.search(r"/Date\((-?\d+)\)/", s or "")
    return datetime.fromtimestamp(int(m.group(1)) / 1000, timezone.utc).isoformat() if m else None


def main():
    rows = fetch()
    by = {r["Naziv"]: r for r in rows}
    out = {"updated": datetime.now(timezone.utc).isoformat(), "stations": []}
    for n in NAMES:
        r = by.get(n)
        if not r:
            continue
        out["stations"].append({
            "name": n.replace("Sava - ", ""), "level_cm": r["ZadnjeOcitanjeVrijednost"],
            "flow_m3s": r["ProtokZadnjeOcitanjeVrijednost"], "time": ms(r["ZadnjeOcitanjeVrijeme"]),
            "state": (r.get("Ikonica") or "").replace(".png", ""),
        })
    main_st = next((s for s in out["stations"] if s["name"] == MAIN.replace("Sava - ", "")), None)
    if not main_st or main_st["level_cm"] is None:
        sys.exit("Nema očitanja za Zagreb")
    hist = []
    try:
        prev = json.loads(urlopen(Request(PREV, headers={"User-Agent": "x"}), timeout=20).read())
        hist = prev.get("history", [])
    except Exception:
        pass
    if not hist or hist[-1]["time"] != main_st["time"]:
        hist.append({"time": main_st["time"], "level_cm": main_st["level_cm"], "flow_m3s": main_st["flow_m3s"]})
    out["history"] = hist[-48:]
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(out, ensure_ascii=False, indent=1))
    print("Zagreb:", main_st, "| povijest:", len(out["history"]))


if __name__ == "__main__":
    main()
