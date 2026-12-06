#!/usr/bin/env python3
"""Probni rad: što nude Meteoalarm, HAK, grad Zagreb, HŽPP i HŽ Infrastruktura. -> out/probe.json"""
import json
from pathlib import Path
from urllib.request import Request, urlopen
from playwright.sync_api import sync_playwright

OUT = Path("out/probe.json"); OUT.parent.mkdir(exist_ok=True)
PLAIN = [
    "https://feeds.meteoalarm.org/feeds/meteoalarm-legacy-atom-croatia",
    "https://feeds.meteoalarm.org/feeds/meteoalarm-legacy-rss-croatia",
    "https://data.zagreb.hr/dataset/7ff5514d-0a1f-4f6c-86bd-8ed9a3c55eee/resource/e48b6992-add0-45a1-ae95-c5d97d8db259/download/data.json",
    "https://hak.hr/info/stanje-na-cestama",
]
PAGES = [
    "https://www.hzpp.hr/hr/informacije?type=info",
    "https://www.hzpp.hr/hr",
    "https://www.hzpp.hr/stanje-u-prometu",
    "https://www.hzpp.hr/hr/stanje-u-prometu",
    "https://www.hzinfra.hr/",
    "https://www.hzinfra.hr/promet/",
]
res = {"plain": [], "pages": [], "requests": []}
for u in PLAIN:
    try:
        r = urlopen(Request(u, headers={"User-Agent": "Mozilla/5.0"}), timeout=30)
        b = r.read().decode("utf-8", "replace")
        res["plain"].append({"url": u, "status": r.status, "type": r.headers.get("content-type"), "len": len(b), "head": b[:3500] if "hak.hr" not in u else b[:200], "text": None})
        if "hak.hr" in u:
            import re
            t = re.sub(r"<script.*?</script>|<style.*?</style>", " ", b, flags=re.S)
            t = re.sub(r"<[^>]+>", " ", t); t = re.sub(r"\s+", " ", t)
            res["plain"][-1]["text"] = t[:9000]
    except Exception as e:
        res["plain"].append({"url": u, "error": str(e)[:200]})
with sync_playwright() as p:
    br = p.chromium.launch()
    for u in PAGES:
        pg = br.new_page(locale="hr-HR")
        def on_resp(r, u=u):
            if r.request.resource_type in ("xhr", "fetch") and r.status == 200:
                try: body = r.text()[:2500]
                except Exception: body = ""
                res["requests"].append({"page": u, "url": r.url, "type": r.headers.get("content-type", ""), "head": body})
        pg.on("response", on_resp)
        try:
            resp = pg.goto(u, wait_until="networkidle", timeout=45000)
            pg.wait_for_timeout(2500)
            txt = pg.inner_text("body")
            links = pg.eval_on_selector_all("a", "e=>e.map(a=>[a.innerText.trim().slice(0,50),a.href]).filter(x=>/promet|stanje|kasnj|obavij|vlak|info/i.test(x[0]+x[1])).slice(0,60)")
            res["pages"].append({"url": u, "status": resp.status if resp else None, "title": pg.title(), "text": txt[:5000], "links": links})
        except Exception as e:
            res["pages"].append({"url": u, "error": str(e)[:300]})
        pg.close()
    br.close()
OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1))
print("ok", len(res["requests"]))
# pokrenuto 19:02
