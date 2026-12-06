#!/usr/bin/env python3
"""Probni rad: gleda što DHMZ i Hrvatske vode nude o vodostaju Save u Zagrebu.
Sprema sve što nađe u out/sava-probe.json (nije za ploču, samo za pregled)."""
import json, re
from pathlib import Path
from urllib.request import Request, urlopen
from playwright.sync_api import sync_playwright

OUT = Path("out/sava-probe.json"); OUT.parent.mkdir(exist_ok=True)
PAGES = [
    "https://hidro.dhz.hr/",
    "https://hidro.dhz.hr/?lang=hr",
    "https://meteo.hr/podaci.php?section=podaci_hidro&param=hidro_vodostaji",
    "https://www.voda.hr/hr/vodostaji",
    "https://vodostaji.voda.hr/",
]
res = {"pages": [], "requests": [], "plain": []}

for u in PAGES:
    try:
        r = urlopen(Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30)
        b = r.read(4000).decode("utf-8", "replace")
        res["plain"].append({"url": u, "status": r.status, "type": r.headers.get("content-type"), "head": b})
    except Exception as e:
        res["plain"].append({"url": u, "error": str(e)[:200]})

with sync_playwright() as p:
    br = p.chromium.launch()
    for u in PAGES[:5]:
        pg = br.new_page(locale="hr-HR")
        def on_resp(r, u=u):
            ct = r.headers.get("content-type", "")
            if r.request.resource_type in ("xhr", "fetch", "document", "script") and r.status == 200 \
               and not r.url.endswith((".js", ".css")):
                try: body = r.text()[:1500]
                except Exception: body = ""
                res["requests"].append({"page": u, "url": r.url, "type": ct, "head": body})
        pg.on("response", on_resp)
        try:
            pg.goto(u, wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(3000)
            txt = pg.inner_text("body")
            links = pg.eval_on_selector_all("a", "e=>e.map(a=>[a.innerText.trim().slice(0,60),a.href]).slice(0,80)")
            res["pages"].append({"url": u, "title": pg.title(), "text": txt[:4000],
                                 "zagreb": [m.group(0) for m in re.finditer(r".{0,80}Zagreb.{0,120}", txt)][:10],
                                 "links": links})
        except Exception as e:
            res["pages"].append({"url": u, "error": str(e)[:300]})
        pg.close()
    br.close()

OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1))
print("zapisano", OUT, len(res["requests"]), "zahtjeva")
