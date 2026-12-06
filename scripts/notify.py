#!/usr/bin/env python3
"""Šalje obavijesti na mobitel (ntfy.sh) kad se nešto važno promijeni.

Što se javlja (svaka stvar samo jednom, stanje se pamti u notified.json na grani data):
  * novo službeno upozorenje DHMZ-a za zagrebačko područje
  * Sava: stanje obrane od poplava nije "normalno" ili je u 6 sati porasla za 40 cm i više
  * mraz: prognozirana temperatura u idućih 18 sati je -3 °C ili niža (jednom dnevno)
  * nova obavijest HŽ-a koja spominje Sesvete
Ako tajna NTFY_TOPIC nije postavljena, skripta ne radi ništa.
Ime teme je ujedno i lozinka: neka bude dugo i nasumično, a poruke ne sadrže osobne podatke.
"""
import hashlib, json, os, sys
from datetime import datetime, timedelta, timezone
from pathlib import Path
from zoneinfo import ZoneInfo
from urllib.request import Request, urlopen

BASE = os.environ.get("DATA_BASE", "https://raw.githubusercontent.com/ivankrivacic-beep/sesvete-podaci/data")
OUT = Path("out/notified.json")
FROST_C = -3.0
SAVA_RISE_CM = 40
LOCAL_RAIL = "Sesvete"       # obavijesti HŽ-a koje sadrže ovu riječ
ZG = ZoneInfo("Europe/Zagreb")      # vrijeme u porukama je zagrebačko, zimi i ljeti


def get(name, default=None):
    try:
        return json.loads(urlopen(Request(f"{BASE}/{name}", headers={"User-Agent": "notify"}), timeout=30).read())
    except Exception as e:
        print("Nedostupno:", name, e)
        return default


def hhmm(iso):
    d = datetime.fromisoformat(iso.replace("Z", "+00:00")).astimezone(ZG)
    return d.strftime("%d.%m. u %H:%M")


def forecast_min(lat, lon, hours=18):
    url = f"https://api.open-meteo.com/v1/forecast?latitude={lat}&longitude={lon}&hourly=temperature_2m&forecast_hours={hours}&timezone=Europe%2FZagreb"
    j = json.loads(urlopen(url, timeout=30).read())
    return min(j["hourly"]["temperature_2m"])


def collect(now, alerts, sava, traffic, tmin):
    """Vraća popis (ključ, naslov, poruka, prioritet 1-5, oznaka)."""
    out = []
    for a in (alerts or {}).get("alerts", []):
        key = f"alert:{a['level']}:{a['type']}:{a['onset']}:{a['expires']}"
        until = f"do {hhmm(a['expires'])}" if a.get("expires") else ""
        out.append((key, f"{a['level_hr']} upozorenje: {a['type']}", f"Službeno upozorenje DHMZ-a za Zagreb, {until}.",
                    4 if a["rank"] >= 2 else 3, "warning"))
    if sava:
        z = next((s for s in sava["stations"] if s["name"] == "Zagreb"), None)
        if z and z.get("state") not in (None, "green"):
            out.append((f"sava-state:{z['state']}:{now:%Y-%m-%d}", "Sava u Zagrebu",
                        f"Stanje obrane od poplava nije normalno ({z['state']}). Vodostaj {z['level_cm']} cm.", 4, "ocean"))
        h = sava.get("history", [])
        if z and len(h) > 1:
            t = datetime.fromisoformat(z["time"].replace("Z", "+00:00"))
            old = [x for x in h if timedelta(hours=5) <= t - datetime.fromisoformat(x["time"].replace("Z", "+00:00")) <= timedelta(hours=7)]
            if old and z["level_cm"] - old[-1]["level_cm"] >= SAVA_RISE_CM:
                out.append((f"sava-rise:{now:%Y-%m-%d-%H}", "Sava raste",
                            f"Vodostaj je u 6 sati porastao za {z['level_cm'] - old[-1]['level_cm']} cm, sada {z['level_cm']} cm.", 4, "ocean"))
    if tmin is not None and tmin <= FROST_C:
        out.append((f"frost:{now:%Y-%m-%d}", "Mraz noćas", f"Prognoza za idućih 18 sati: najniža temperatura {tmin:.0f} °C.", 3, "snowflake"))
    for n in ((traffic or {}).get("rail") or {}).get("notices", []):
        if LOCAL_RAIL in n["text"]:
            out.append((f"rail:{hashlib.sha1(n['text'].encode()).hexdigest()[:12]}", "Vlakovi: Sesvete", n["text"][:300], 3, "train"))
    return out


def send(topic, title, message, priority, tag):
    body = json.dumps({"topic": topic, "title": title, "message": message, "priority": priority, "tags": [tag]}).encode()
    urlopen(Request("https://ntfy.sh/", data=body, headers={"Content-Type": "application/json"}), timeout=30).read()


def main():
    topic = os.environ.get("NTFY_TOPIC", "").strip()
    if not topic:
        print("NTFY_TOPIC nije postavljen, obavijesti su isključene.")
        return
    now = datetime.now(timezone.utc)
    state = get("notified.json", None)
    first = state is None
    keys = (state or {}).get("keys", {})
    tmin = None
    try:
        tmin = forecast_min(os.environ["HOME_LAT"], os.environ["HOME_LON"])
    except Exception as e:
        print("Prognoza nedostupna:", e)
    items = collect(now, get("alerts.json"), get("sava.json"), get("traffic.json"), tmin)
    sent = 0
    if first:
        send(topic, "Obavijesti su uključene", "Ploča za Sesvete će vas javiti kad stigne upozorenje, Sava naraste, padne mraz ili HŽ objavi nešto za Sesvete.", 3, "bell")
    for key, title, msg, prio, tag in items:
        if key in keys:
            continue
        try:
            send(topic, title, msg, prio, tag)
            keys[key] = now.isoformat(); sent += 1
        except Exception as e:
            print("Slanje nije uspjelo:", title, e)
    cutoff = now - timedelta(days=7)
    keys = {k: v for k, v in keys.items() if datetime.fromisoformat(v) > cutoff}
    OUT.parent.mkdir(exist_ok=True)
    OUT.write_text(json.dumps({"updated": now.isoformat(), "keys": keys}, indent=1))
    print("Poslano obavijesti:", sent)


if __name__ == "__main__":
    main()
