# eBay Tech Scraper

Univerzalni Playwright scraper za eBay tech kategorije. Isti kod radi za laptope,
desktop računare, GPU-ove, telefone, monitore, kamere, konzole i ostalo — dovoljno
je promeniti URL ili izabrati kategoriju iz kataloga.

## Šta izvlači

```json
{
  "url": "https://www.ebay.com/itm/318674725272",
  "title": "4K 64G HDMI TV Video Game Stick...",
  "description": null,
  "category": "laptops",
  "category_name": "Laptops & Netbooks",
  "page": 3,
  "source": "ebay.com",
  "scraped_at": "2026-12-01T..."
}
```

Opis je `null` jer eBay agresivno blokira `/itm/...` detail strane. Za opise je
bolje koristiti eBay Browse API.

## Repo contents

- `ebay_tech_scraper.py` — main scraper
- `ebay_tech_categories.json` — 37 verified eBay tech categories
- `ebay_category_counts.py` — reads eBay's result count per category
- `build_coverage_report.py`, `build_coverage_md.py`, `parse_run_quality.py` — analysis helpers
- `docs/coverage-report.md` / `.csv` — extracted vs eBay totals from the example run
- `examples/sample.jsonl` — 20 sample rows
- `requirements.txt` — Playwright + pymongo

Generated `data/`, proxy files, `.env` and credentials are gitignored.

## Instalacija

```bash
pip install -r requirements.txt
python -m playwright install chromium
```

## Liste kategorija

```bash
python ebay_tech_scraper.py --list
```

Katalog je u `ebay_tech_categories.json` i sadrži verifikovane eBay kategorije:
laptops, desktops, tableti, GPU, CPU, RAM, matične, kućišta, hlađenje, monitori,
storage, tastature, štampači, mreža, telefoni, smart satovi, konzole, VR, kamere,
TV/audio, smart home, auto elektronika, 3D štampači i refurbished.

## Primeri

Jedna kategorija, prve 3 strane:

```bash
python ebay_tech_scraper.py --category laptops --max-pages 3 --out data/laptops.jsonl
```

GPU, sve dok eBay vraća oglase (do `--hard-max`, default 100):

```bash
python ebay_tech_scraper.py --category gpus --out data/gpus.jsonl
```

Proizvoljan eBay URL:

```bash
python ebay_tech_scraper.py --url "https://www.ebay.com/b/Laptops-Netbooks/175672/bn_1648276" \
  --max-pages 5 --out data/custom.jsonl
```

Više kategorija odjednom:

```bash
python ebay_tech_scraper.py --category laptops --category gpus --category monitors \
  --max-pages 2 --out data/tech_sample.jsonl
```

Prva strana svih kategorija (veliki run, koristi `--max-pages`):

```bash
python ebay_tech_scraper.py --all --max-pages 1 --out data/tech_all_p1.jsonl
```

## Proxy podrška

Bez proxija ide direktno. Sa proxy fajlom rotira kroz pool i hladi proxy posle
greške:

```bash
python ebay_tech_scraper.py --category laptops --max-pages 5 \
  --proxies "C:\path\to\proxies.json" --out data/laptops.jsonl
```

Prihvatа format:

- `http://user:pass@host:port`
- `host:port:user:pass`
- `host:port`
- JSON lista URL-ova ili objekata sa `server`/`username`/`password`

Ako svi proxiji padnu, skripta prelazi na direktnu konekciju (jedan pokušaj), pa
nastavlja dalje. Broj rotacija po strani kontroliše `--max-proxy-rotations`.

## MongoDB

Isti run može da upisuje u MongoDB. Podrazumevana baza/kolekcija su
`ebay_tech.listings`; dokument se upsert-uje po `url`. Primarna kategorija je u
polju `category`; `categories` i `category_names` su nizovi pripremljeni za
multi-label podatke (u ovom run-u svaki URL je prvi put viđen u jednoj
kategoriji).

```bash
export MONGO_URI="mongodb://user:pass@host:27018/?authSource=admin&directConnection=true"
python ebay_tech_scraper.py --all --max-pages 3 \
  --proxies proxies.json \
  --out data/ebay_tech.jsonl \
  --mongo-db ebay_tech --mongo-collection listings
```

Ili eksplicitno:

```bash
python ebay_tech_scraper.py --category gpus --max-pages 2 \
  --mongo "mongodb://user:pass@host:27018/?authSource=admin&directConnection=true"
```

Dokument izgleda ovako:

```json
{
  "_id": "...",
  "url": "https://www.ebay.com/itm/318674725272",
  "title": "4K 64G HDMI TV Video Game Stick...",
  "description": null,
  "source": "ebay.com",
  "category": "video-games",
  "last_category": "video-games",
  "last_page": 1,
  "categories": ["video-games"],
  "category_names": ["Video Games & Consoles"],
  "first_seen": "2026-12-02T...",
  "last_seen": "2026-12-02T...",
  "scraped_at": "2026-12-02T..."
}
```

`--mongo-batch` kontroliše koliko upserta ide u jednom bulk write-u (default 200).
Unique index na `url` se pravi automatski.

## Politeness

- Jedna strana u jednom trenutku, bez paralelnih zahteva.
- Default `--delay 5` + jitter do 1.5s.
- `--retries 3` samo za prolazne Error Page.
- Stop posle `--empty-streak 5` praznih strana.
- `--headed` je dostupan ako headless bude blokiran; sporiji je ali manje upadljiv.
- Nema stealth plugin-ova, lažnih fingerprint-a ni rešavanja CAPTCHA.

## Coverage report

Example run (3 pages per category) je izvukao 3.943 unique oglasa. Detaljan
izveštaj — izvučeno vs eBay count po kategoriji, procena strana/sati za 100% i
kvalitet po stranici — je u:

- [`docs/coverage-report.md`](docs/coverage-report.md)
- [`docs/coverage-report.csv`](docs/coverage-report.csv)
- [`docs/run-quality.json`](docs/run-quality.json)

Kratko: standardne kategorije vraćaju ~40–65 kartica po strani uz skoro 100%
uspešnih strana. Ukupna pokrivenost je niska jer je run bio ograničen na 3 strane
po kategoriji, a eBay inventory je ogroman.

## Napomene

- `rt=nc` se automatski uklanja jer eBay sa njim vraća Error Page.
- eBay povremeno vraća Error Page i kad je sve ispravno; retry i rotacija pomažu,
  ali pokrivenost neće biti 100%.
- Na browse stranama eBay umeša sponsored/recommended kartice, pa se može naći
  i poneki oglas iz druge kategorije.
- Proveri eBay robots.txt i Uslove korišćenja pre ozbiljnog run-a. Za produkciju
  i tačne opise koristi eBay Browse API.

## Fajlovi

- `ebay_tech_scraper.py` — scraper
- `ebay_tech_categories.json` — katalog kategorija
- `requirements.txt` — Playwright + pymongo
