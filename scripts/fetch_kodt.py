#!/usr/bin/env python3
"""Čita cijenu dionice KODT sa stranice Zagrebačke burze -> out/kodt.json.

Stranica ubacuje cijenu skriptom, pa se otvara headless preglednikom
(Playwright). Podaci na burzi kasne 15 minuta. Samo prikaz cijene,
bez ikakvog trgovanja.
"""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

URL = "https://zse.hr/hr/papir/310?isin=HRKODTRA0007"
OUT = Path("out/kodt.json")


def num(s):
    """'4.940,00' -> 4940.0 ; '+0,82' -> 0.82"""
    return float(s.replace(".", "").replace(",", ".").replace("+", ""))


def parse(text):
    """Vadi brojke iz teksta stranice. Diže grešku ako nešto ne nađe."""
    t = re.sub(r"[ \t ]+", " ", text)
    price = re.search(r"(\d{1,3}(?:\.\d{3})*,\d{2})\s*EUR\s*([+\-−]?\d+,\d+)\s*%", t)
    if not price:
        raise ValueError("cijena i promjena nisu pronađene")
    change = num(price.group(2).replace("−", "-"))
    out = {"price": num(price.group(1)), "change_pct": change, "currency": "EUR"}

    m = re.search(r"Datum\s*(\d{2}\.\d{2}\.\d{4})\.", t)
    out["last_trade_date"] = m.group(1) if m else None
    m = re.search(r"Najviša cijena\s*(\d{1,3}(?:\.\d{3})*,\d{2})", t)
    out["high_52w"] = num(m.group(1)) if m else None
    m = re.search(r"Najniža cijena\s*(\d{1,3}(?:\.\d{3})*,\d{2})", t)
    out["low_52w"] = num(m.group(1)) if m else None
    m = re.search(r"KODT\s*[^\d+\-]{0,5}([+\-−]\d+,\d+)\s*%", t)
    out["month_pct"] = num(m.group(1).replace("−", "-")) if m else None
    m = re.search(r"CBX\s*[^\d+\-]{0,5}([+\-−]\d+,\d+)\s*%", t)
    out["month_index_pct"] = num(m.group(1).replace("−", "-")) if m else None
    out["market_open"] = "Trgovina je zatvorena" not in t
    return out


def main():
    with sync_playwright() as p:
        browser = p.chromium.launch()
        page = browser.new_page(locale="hr-HR")
        page.goto(URL, wait_until="networkidle", timeout=60000)
        page.wait_for_selector("text=EUR", timeout=30000)
        page.wait_for_timeout(1500)
        text = page.inner_text("body")
        browser.close()

    data = parse(text)
    data.update({
        "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "symbol": "KODT",
        "name": "Končar D&ST",
        "isin": "HRKODTRA0007",
        "source": "Zagrebačka burza (odgoda 15 min)",
        "url": URL,
    })
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps(data, ensure_ascii=False, indent=1) + "\n")
    print("Zapisano:", data["price"], data["change_pct"])


if __name__ == "__main__":
    if len(sys.argv) > 1 and sys.argv[1] == "--parse-file":  # za probu bez mreže
        print(json.dumps(parse(Path(sys.argv[2]).read_text()), ensure_ascii=False))
    else:
        main()
