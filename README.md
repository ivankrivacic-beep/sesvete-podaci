# Podaci za nadzornu ploču Sesvete

Tri radna tijeka na GitHub Actions: potresi (EMSC), dionice s Zagrebačke burze i snimka aviona u krugu od 10 km.
Svaki sprema svoj JSON na granu `data`, a nadzorna ploča ga čita preko raw.githubusercontent.com.

## Postavljanje (jednom, oko 10 minuta)

1. Na github.com napravite **javni** repozitorij, npr. `sesvete-podaci`.
2. Prenesite u njega sadržaj ove mape (`scripts/`, `.github/`, `.gitignore`).
   Mapa `.github` je skrivena; na računalu uključite prikaz skrivenih datoteka.
3. **Settings → Secrets and variables → Actions → New repository secret**, dodajte dvije tajne:
   - `HOME_LAT` = `45.8218`
   - `HOME_LON` = `16.1068`
4. **Settings → Actions → General → Workflow permissions**: odaberite *Read and write permissions* i spremite.
5. Kartica **Actions**: pokrenite ručno (*Run workflow*) redom **Potresi**, **Avioni**, **Dionice**.
6. Nakon prvog uspješnog pokretanja u repozitoriju se pojavi grana `data` s datotekama
   `quakes.json`, `planes.json`, `stocks.json`.
7. U `sesvete-dashboard-v2.html` pronađite redak `const DATA_BASE = '';` i upišite
   `const DATA_BASE = 'https://raw.githubusercontent.com/VASE-KORISNICKO-IME/sesvete-podaci/data';`

## Što treba znati

- GitHub ne pokreće zadatke češće od svakih 5 minuta i često kasni 5 do 15 minuta, pa su avioni snimka, ne prikaz uživo.
- Repozitorij ne dobiva novi commit svaki put: grana `data` uvijek ima samo jedan commit.
- Nova dionica: u datoteci `stocks-list.json` dodajte redak (simbol, naziv, ISIN iz adrese stranice na zse.hr). Zadatak se pokrene sam.
- Ako dionica prestane raditi, burza je vjerojatno promijenila izgled stranice. Pokrenite *Dionice* ručno
  i pogledajte grešku u zapisniku; skripta `fetch_stocks.py` čita brojke iz teksta stranice.
- Podaci o dionici kasne 15 minuta i služe samo za pregled, ne za trgovanje.
- Prije automatskog čitanja stranice burze pročitajte njezine uvjete korištenja (zse.hr, podnožje stranice).
- Ako koordinate stavite u kod umjesto u tajne, vidjet će ih svi, jer je repozitorij javan.
