#!/usr/bin/env python3
"""Probni rad za karticu 'Iz Sesveta': pravila (robots.txt) i građa dviju stranica. -> out/probe-news.json"""
import json, re
from pathlib import Path
from urllib.request import Request, urlopen
from urllib.robotparser import RobotFileParser

OUT = Path("out/probe-news.json"); OUT.parent.mkdir(exist_ok=True)
UA = "Mozilla/5.0 (compatible; SesvetePloca/1.0)"
SITES = {
    "sesvete-danas": ("https://www.sesvete-danas.hr", ["/", "/vijesti", "/rss", "/feed"]),
    "ns-sesvete": ("https://ns-sesvete.hr", ["/", "/feed"]),
}
res = {}
for name, (base, paths) in SITES.items():
    r = {"robots": None, "pages": []}
    rp = None
    try:
        txt = urlopen(Request(base + "/robots.txt", headers={"User-Agent": UA}), timeout=25).read().decode("utf-8", "replace")
        r["robots"] = txt[:1500]
        rp = RobotFileParser(); rp.parse(txt.splitlines())
        r["allowed"] = {p: rp.can_fetch(UA, base + p) for p in paths}
    except Exception as e:
        r["robots_error"] = str(e)[:200]
    for p in paths:
        if rp is not None and not rp.can_fetch(UA, base + p):
            r["pages"].append({"path": p, "skipped": "robots.txt ne dopušta"})
            continue
        try:
            resp = urlopen(Request(base + p, headers={"User-Agent": UA}), timeout=25)
            html = resp.read().decode("utf-8", "replace")
            feeds = re.findall(r'<link[^>]+type="application/(?:rss|atom)\+xml"[^>]*>', html)
            r["pages"].append({"path": p, "status": resp.status, "type": resp.headers.get("content-type"), "len": len(html),
                               "feeds": feeds[:3],
                               "head": html[:600] if "xml" in (resp.headers.get("content-type") or "") else None,
                               "article_samples": re.findall(r'<a[^>]+href="[^"]+"[^>]*>[^<]{25,120}</a>', html)[:12]})
        except Exception as e:
            r["pages"].append({"path": p, "error": str(e)[:160]})
    res[name] = r
OUT.write_text(json.dumps(res, ensure_ascii=False, indent=1))
print("ok")
