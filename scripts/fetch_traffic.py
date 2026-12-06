#!/usr/bin/env python3
"""Promet u Zagrebu i okolici -> out/traffic.json.

  * željeznica: dnevne obavijesti HŽ Putničkog prijevoza (nisu kašnjenja uživo)
  * ceste: izvješće HAK-a, izdvojeno samo ono što se tiče zagrebačkog područja
  * zatvorene ulice: otvoreni podaci Grada Zagreba, poredane po udaljenosti od kuće
Koordinate kuće čitaju se iz tajni HOME_LAT i HOME_LON. Samo prikaz podataka.
"""
import html, json, math, os, re, sys
from datetime import datetime, timezone
from pathlib import Path
from urllib.request import Request, urlopen

OUT = Path("out/traffic.json")
HZPP = "https://www.hzpp.hr/hr/informacije?type=info"
HAK = "https://hak.hr/info/stanje-na-cestama"
ZG = "https://data.zagreb.hr/dataset/7ff5514d-0a1f-4f6c-86bd-8ed9a3c55eee/resource/e48b6992-add0-45a1-ae95-c5d97d8db259/download/data.json"

# Što se smatra "našim područjem" (mijenja se ovdje)
RAIL_LOCAL = r"Zagreb|Sesvete|Dugo Selo|Gajnice|Kustošij|Savski Marof|Harmica|Zaprešić|Velika Gorica|Vrbovec|Ivanić"
ROAD_LOCAL = r"Zagreb zapad|Zagreb istok|Zagreb jug|Zagreb sjever|Grad[au] Zagreb|Jankomir|Lučko|Sesvete|Sveta Helena|Jakuševec|Zaprešić|Samobor|Velika Gorica|Dugo Selo|Ivanić|Demerje|zagrebačk|Zagrebačk"
MONTHS = "siječnja|veljače|ožujka|travnja|svibnja|lipnja|srpnja|kolovoza|rujna|listopada|studenoga|studenog|prosinca"
SUBTYPES = {"ROAD_CLOSED_CONSTRUCTION": "radovi", "ROAD_CLOSED_EVENT": "događaj", "ROAD_CLOSED_HAZARD": "opasnost"}


def norm(t):
    return re.sub(r"[ \t ﻿]+", " ", t)


def parse_rail(text):
    m = re.search(r"Zadnja izmjena:\s*([^\n]+)", text)
    body = re.search(r"Dnevne obavijesti[^\n]*\n(.*?)(?:Međunarodni promet|Informacije možete)", text, re.S)
    if not body:
        raise ValueError("HŽPP: nema dnevnih obavijesti")
    head = re.search(r"Dnevne obavijesti[^\n]*", text).group(0).strip()
    lines = [norm(l).strip() for l in body.group(1).splitlines()]
    lines = [l for l in lines if l and "preuzeti vozni red" not in l]
    notices = [{"text": l, "local": bool(re.search(RAIL_LOCAL, l))} for l in lines]
    return {"updated": m.group(1).strip() if m else None, "title": head, "notices": notices}


def parse_roads(text):
    t = norm(text).replace("\n", " ")
    t = re.sub(r"\s+", " ", t)
    m = re.search(r"Prohodnost cesta Ažurirano (\d{1,2}\.\d{1,2}\.\d{4}\.? \d{1,2}:\d{2})", t)
    if not m:
        raise ValueError("HAK: nema izvješća")
    start = m.end()
    nxt = re.search(r"IZVANREDNI PROMETNI DOGAĐAJI|AUTOCESTE A1", t[start:])
    summary = t[start:start + nxt.start()].strip() if nxt else t[start:start + 600]
    # sažetak: samo rečenice o uvjetima koje se tiču unutrašnjosti (zima, poledica, magla, zastoji)
    sents = re.split(r"(?<=[.!])\s+", summary)
    keep = [s for s in sents if re.search(r"unutrašnjost|poledic|magl|zastoj|kolnik|vidljivost|snijeg|oluja|vjetar", s, re.I)
            and not re.search(r"Jadransk|DC8|Senj|Karlobag|Pelješ|Dalmaci|autobus[ae]? na kat", s)]
    body = t[start:]
    end = re.search(r"(?:Vremenski uvjeti|Željeznički promet|Granični prijelazi|Pomorski promet) Ažurirano", body)
    if end:                                  # samo dio o autocestama i državnim cestama
        body = body[:end.start()]
    # razdvoji na dionice prema naslovima (A3 Bregana-..., DC1 Macelj-...)
    parts = re.split(r"(?=\b(?:A\d{1,2}|DC\d{1,3}) [A-ZČĆŠŽĐ][\wČĆŠŽĐčćšžđ.]*(?:[-–][A-ZČĆŠŽĐ][\wČĆŠŽĐčćšžđ.]*)+)", body)
    items, seen = [], set()
    for part in parts:
        h = re.match(r"(A\d{1,2}|DC\d{1,3}) ([^ ]+)", part)
        road = h.group(1) if h else None
        pieces = re.split(rf"(?=IZVANREDNI PRIJEVOZ)|(?=\bdo \d{{1,2}}\. (?:{MONTHS})\b)", part)
        for p in pieces:
            p = p.strip()
            cut = re.search(r" (?:DC\d{1,3}|A\d{1,2}) [A-ZČĆŠŽĐ]", p[20:])
            if cut:
                p = p[:20 + cut.start()]
            if len(p) < 60 or not re.search(ROAD_LOCAL, p) or re.search(r"prijevozi? tereta|Luka Ploče|vlak \d+", p):
                continue
            if road and not p.startswith(road):
                p = f"{road}: {p}" if not p.startswith("IZVANREDNI") else f"{road}: izvanredni prijevoz{p[len('IZVANREDNI PRIJEVOZ'):]}"
            p = p if len(p) <= 320 else p[:317].rsplit(' ', 1)[0] + '…'
            if p not in seen:
                seen.add(p); items.append(p)
    return {"updated": m.group(1), "summary": " ".join(keep)[:500], "local": items[:12]}


def dist_km(a, b, c, d):
    p = math.pi / 180
    x = math.sin((c - a) * p / 2) ** 2 + math.cos(a * p) * math.cos(c * p) * math.sin((d - b) * p / 2) ** 2
    return 12742 * math.asin(math.sqrt(x))


def parse_closures(rows, lat, lon, now):
    out, seen = [], set()
    for r in rows:
        try:
            pts = [float(v) for v in r["polyline"].split()]
            pairs = list(zip(pts[0::2], pts[1::2]))
            d = min(dist_km(lat, lon, la, lo) for la, lo in pairs)
        except Exception:
            continue
        st, en = r.get("expectedStartTime"), r.get("expectedEndTime")
        if st and datetime.fromisoformat(st) > now:
            continue
        if en and datetime.fromisoformat(en) < now:
            continue
        key = (r.get("street"), en)
        if key in seen:
            continue
        seen.add(key)
        out.append({"street": r.get("street") or "Bez naziva", "why": SUBTYPES.get(r.get("subtype"), "zatvoreno"),
                    "until": en, "km": round(d, 1)})
    out.sort(key=lambda x: x["km"])
    return out


def main():
    lat, lon = float(os.environ["HOME_LAT"]), float(os.environ["HOME_LON"])
    now = datetime.now(timezone.utc)
    result = {"updated": now.isoformat()}
    errors = []
    from playwright.sync_api import sync_playwright
    with sync_playwright() as p:
        br = p.chromium.launch()
        pg = br.new_page(locale="hr-HR")
        try:                                # HŽPP stranica se crta skriptom, treba preglednik
            pg.goto(HZPP, wait_until="networkidle", timeout=60000)
            pg.wait_for_timeout(1500)
            result["rail"] = parse_rail(pg.inner_text("body"))
        except Exception as e:
            errors.append(f"rail: {e}")
        finally:
            pg.close()
        br.close()
    try:                                    # HAK izvješće je običan HTML (preglednik ne vraća skriveni tekst)
        raw = urlopen(Request(HAK, headers={"User-Agent": "Mozilla/5.0"}), timeout=40).read().decode("utf-8", "replace")
        raw = re.sub(r"<(script|style).*?</\1>", " ", raw, flags=re.S)
        result["roads"] = parse_roads(html.unescape(re.sub(r"<[^>]+>", " ", raw)))
    except Exception as e:
        errors.append(f"roads: {e}")
    try:
        rows = json.loads(urlopen(Request(ZG, headers={"User-Agent": "Mozilla/5.0"}), timeout=30).read())
        cl = parse_closures(rows, lat, lon, now)
        result["closures"] = {"total": len(cl), "nearest": cl[:12]}
    except Exception as e:
        errors.append(f"closures: {e}")
    result["errors"] = errors
    if not any(k in result for k in ("rail", "roads", "closures")):
        sys.exit("Nijedan izvor nije dostupan: " + "; ".join(errors))
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps(result, ensure_ascii=False, indent=1))
    print({k: (len(v.get("notices", v.get("local", v.get("nearest", [])))) if isinstance(v, dict) else v) for k, v in result.items()})


if __name__ == "__main__":
    main()
