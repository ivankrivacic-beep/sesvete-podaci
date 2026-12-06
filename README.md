# Podaci za nadzornu ploču Sesvete

Radni tijekovi na GitHub Actions skupljaju podatke i spremaju ih kao JSON na granu `data`.
Nadzorna ploča (`sesvete-dashboard-v2.html`) ih čita preko raw.githubusercontent.com.

| Radni tijek | Skripta | Datoteka na grani `data` | Izvor | Koliko često |
|---|---|---|---|---|
| Potresi | `fetch_quakes.py` | `quakes.json` | EMSC | 15 min |
| Avioni | `fetch_planes.py` | `planes.json` | adsb.lol | 5 min (GitHub kasni) |
| Dionice | `fetch_stocks.py` | `stocks.json` | Zagrebačka burza | radnim danom |
| Sava | `fetch_sava.py` | `sava.json` | Hrvatske vode (vodostaji.voda.hr) | 30 min |
| Obavijesti | `notify.py` | `notified.json` (što je već javljeno) | šalje na ntfy.sh | 30 min |
| Promet i upozorenja | `fetch_alerts.py`, `fetch_traffic.py` | `alerts.json`, `traffic.json` | Meteoalarm (DHMZ), HŽPP, HAK, Grad Zagreb | 30 min |

## Kako dodati novi izvor podataka

1. Napišite `scripts/fetch_nesto.py` koji upiše `out/nesto.json` (pogledajte `fetch_sava.py` kao najjednostavniji primjer).
2. Kopirajte neki postojeći radni tijek iz `.github/workflows/`, promijenite ime, skriptu i datoteku.
   Dodajte `push: paths: scripts/fetch_nesto.py` da se pokrene sam čim pošaljete promjenu.
3. U ploči dodajte kartice: funkciju `applyNesto(j)` i redak `feed('nesto.json', applyNesto)` u bloku POKRETANJE.

## Što treba znati

- GitHub ne pokreće zadatke češće od svakih 5 minuta i često kasni 5 do 15 minuta.
- Grana `data` uvijek ima samo jedan commit (nema povijesti).
- Nova dionica: u `stocks-list.json` dodajte redak (simbol, naziv, ISIN). Zadatak se pokrene sam.
- Vlakovi: HŽPP objavljuje dnevne obavijesti o rasporedu i zamjenskom prijevozu, ne kašnjenja uživo.
  Skripta izdvaja obavijesti koje spominju zagrebačko područje (popis riječi je na vrhu `fetch_traffic.py`).
- Ceste: izvješće HAK-a je slobodan tekst, pa se zagrebačke stavke izdvajaju po nazivima čvorova i mjesta
  (`ROAD_LOCAL` u `fetch_traffic.py`). Ako HAK promijeni oblik izvješća, skripta javi grešku umjesto krivih podataka.
- Upozorenja: filtriraju se po nazivu područja (`AREA` u `fetch_alerts.py`).
- Ako neki izvor promijeni izgled stranice, pokrenite radni tijek ručno i pogledajte grešku u zapisniku.
- Prije automatskog čitanja stranica (burza, HŽ, HAK) pročitajte njihove uvjete korištenja.
- Tajne `HOME_LAT` i `HOME_LON` (Settings → Secrets → Actions) ne stavljajte u kod, repozitorij je javan.
- Podaci o dionici kasne 15 minuta i služe samo za pregled, ne za trgovanje.

## Obavijesti na mobitel (ntfy)

1. Na mobitel instalirajte aplikaciju **ntfy** i pretplatite se na temu s dugim nasumičnim imenom (npr. `sesvete-k7x2p9qm4w`).
2. U repozitoriju: **Settings → Secrets and variables → Actions → New repository secret**, ime `NTFY_TOPIC`, vrijednost je to isto ime teme.
3. Radni tijek **Obavijesti** pokrenite jednom ručno. Stigne poruka "Obavijesti su uključene".
4. Što se javlja i pragovi (mraz, porast Save) su na vrhu `scripts/notify.py`.
Ime teme je ujedno i lozinka: tko ga zna, može čitati i slati. Poruke ne sadrže osobne podatke.
