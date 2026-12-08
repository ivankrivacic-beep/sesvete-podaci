#!/usr/bin/env python3
"""Čita cijene dionica sa stranica Zagrebačke burze -> out/stocks.json.

Popis dionica je u datoteci stocks-list.json (simbol, naziv, ISIN). Novu dionicu
dodate tako da u tu datoteku dodate jedan redak. Stranica ubacuje cijenu
skriptom, pa se otvara headless preglednikom (Playwright). Podaci na burzi
kasne 15 minuta. Samo prikaz cijena, bez ikakvog trgovanja.
"""
import json
import re
import sys
from datetime import datetime, timezone
from pathlib import Path

from playwright.sync_api import sync_playwright

LIST = Path("stocks-list.json")
OUT = Path("out/stocks.json")
URL = "https://zse.hr/hr/papir/310?isin={isin}"
NUM = r"\d{1,3}(?:\.\d{3})*,\d{2}"
SIGN = r"[+\-−–]"


def num(s):
    """'4.940,00' -> 4940.0 ; '−0,82' -> -0.82"""
    s = s.replace("−", "-").replace("–", "-")
    return float(s.replace(".", "").replace(",", ".").replace("+", ""))


def parse(text, symbol):
    """Vadi brojke iz teksta stranice. Diže grešku ako cijenu ne nađe."""
    t = re.sub(r"[ \t ]+", " ", text)
    price = re.search(rf"({NUM})\s*EUR\s*({SIGN}?\d+,\d+)\s*%", t)
    if price:
        out = {"price": num(price.group(1)), "change_pct": num(price.group(2)), "currency": "EUR"}
    else:
        # slabo likvidna dionica (npr. JNAF): stranica pokazuje cijenu bez postotka promjene
        only = re.search(rf"({NUM})\s*EUR", t)
        if not only:
            raise ValueError("cijena i promjena nisu pronađene")
        out = {"price": num(only.group(1)), "change_pct": 0.0, "currency": "EUR"}

    def grab(pattern, conv=num):
        m = re.search(pattern, t)
        return conv(m.group(1)) if m else None

    out["last_trade_date"] = grab(r"Datum\s*(\d{2}\.\d{2}\.\d{4})\.", str)
    out["high_52w"] = grab(rf"Najviša cijena\s*({NUM})")
    out["low_52w"] = grab(rf"Najniža cijena\s*({NUM})")
    out["month_pct"] = grab(rf"{re.escape(symbol)}\s*[^\d+\-−–]{{0,5}}({SIGN}\d+,\d+)\s*%")
    out["month_index_pct"] = grab(rf"CBX\s*[^\d+\-−–]{{0,5}}({SIGN}\d+,\d+)\s*%")
    out["market_open"] = "Trgovina je zatvorena" not in t
    return out


def read_stock(browser, s):
    page = browser.new_page(locale="hr-HR")
    try:
        url = URL.format(isin=s["isin"])
        page.goto(url, wait_until="networkidle", timeout=60000)
        page.wait_for_selector("text=EUR", timeout=30000)
        page.wait_for_timeout(1500)
        body = page.inner_text("body")
        try:
            data = parse(body, s["symbol"])
        except ValueError:
            print("--- tekst stranice", s["symbol"], "---")
            print(re.sub(r"\s+", " ", body)[:1500])
            raise
    finally:
        page.close()
    data.update({"symbol": s["symbol"], "name": s["name"], "isin": s["isin"], "url": url})
    return data


def main():
    stocks = json.loads(LIST.read_text(encoding="utf-8"))
    results, errors = [], []
    with sync_playwright() as p:
        browser = p.chromium.launch()
        for s in stocks:
            try:
                r = read_stock(browser, s)
                results.append(r)
                print(s["symbol"], r["price"], r["change_pct"])
            except Exception as e:  # noqa: BLE001 - jedna dionica ne smije srušiti ostale
                errors.append(f"{s['symbol']}: {e}")
                print("Greška", s["symbol"], e)
        browser.close()
    if not results:
        raise SystemExit("Nijedna dionica nije pročitana: " + "; ".join(errors))
    OUT.parent.mkdir(parents=True, exist_ok=True)
    OUT.write_text(json.dumps({
        "updated": datetime.now(timezone.utc).isoformat(timespec="seconds"),
        "source": "Zagrebačka burza (odgoda 15 min)",
        "stocks": results,
        "errors": errors,
    }, ensure_ascii=False, indent=1) + "\n")
    if errors:
        print("Upozorenje, neke dionice nisu pročitane:", errors)


if __name__ == "__main__":
    if len(sys.argv) > 2 and sys.argv[1] == "--parse-file":  # za probu bez mreže
        print(json.dumps(parse(Path(sys.argv[2]).read_text(), sys.argv[3]), ensure_ascii=False))
    else:
        main()
