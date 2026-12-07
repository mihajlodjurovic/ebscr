import json
from pathlib import Path

BASE = Path(__file__).resolve().parent
report = json.loads((BASE / "data" / "ebay_coverage_report.json").read_text(encoding="utf-8"))
quality = json.loads((BASE / "data" / "ebay_run_quality.json").read_text(encoding="utf-8"))

lines = []
lines.append("# eBay tech coverage report")
lines.append("")
lines.append("Uporedba onoga što je scraper izvukao sa brojem rezultata koji eBay prikazuje za svaku kategoriju.")
lines.append("")
lines.append("## Sažetak")
known = [r for r in report if r["ebay_total"]]
extracted_known = sum(r["extracted"] for r in known)
total_known = sum(r["ebay_total"] for r in known)
lines.append(f"- Ukupno izvučeno: **{sum(r['extracted'] for r in report):,}** unique oglasa")
lines.append(f"- Kategorija sa poznatim eBay count-om: **{len(known)} / {len(report)}**")
lines.append(f"- Zbir eBay count-ova (nije unique, kategorije se preklapaju): **{total_known:,}**")
lines.append(f"- Weighted coverage nad poznatim kategorijama: **{extracted_known * 100 / total_known:.5f}%**")
lines.append("- Scraper je radio **3 strane po kategoriji**; coverage je zato nizak po dizajnu, ne zbog parsera.")
lines.append("")
lines.append("## Coverage po kategorijama")
lines.append("")
lines.append("| Kategorija | Izvučeno | eBay ukupno | Coverage | Strana | Oglasa/strana | Strana za 100% | Sati za 100%* |")
lines.append("|---|---:|---:|---:|---:|---:|---:|---:|")
for r in sorted(report, key=lambda x: (x["coverage_percent"] is None, -(x["coverage_percent"] or 0))):
    total = f"{r['ebay_total']:,}" if r["ebay_total"] else "n/a"
    cov = f"{r['coverage_percent']:.4f}%" if r["coverage_percent"] is not None else "n/a"
    pages = f"{r['pages_needed_for_100pct']:,}" if r["pages_needed_for_100pct"] else "n/a"
    hours = f"{r['hours_needed_at_8s_page']:.1f}h" if r["hours_needed_at_8s_page"] else "n/a"
    lines.append(
        f"| {r['name']} | {r['extracted']:,} | {total} | {cov} | {r['pages_seen']} | "
        f"{r['items_per_page']} | {pages} | {hours} |"
    )
lines.append("")
lines.append("*Gruba procena: 8 sekundi po strani (5s delay + ~3s učitavanje), bez blokada.")
lines.append("")
lines.append("## Kvalitet scrapera po stranici")
lines.append("")
lines.append("| Kategorija | Pokušano | Uspešno | Success rate | Prosečno kartica/strana | Fail events | Recovery |")
lines.append("|---|---:|---:|---:|---:|---:|---:|")
for slug, q in sorted(quality.items(), key=lambda item: -item[1]["avg_raw_per_success"]):
    lines.append(
        f"| {slug} | {q['pages_attempted']} | {q['pages_success']} | {q['success_rate']}% | "
        f"{q['avg_raw_per_success']} | {q['failure_events']} | {q['recovered']} |"
    )
lines.append("")
lines.append("## Zaključak")
lines.append("- Standardne kategorije vraćaju **~40–65 kartica po strani** i imaju **100% uspešnih strana**.")
lines.append("- Najniži coverage je posledica ogromnog eBay inventory-ja i ograničenja na 3 strane, ne loše ekstrakcije.")
lines.append("- `video-games`, `cameras`, `tv-audio`, `computers-all`, `phones-all` vraćaju landing layout sa samo 8 kartica.")
lines.append("- Potpuni crawl je praktičan samo za manje kategorije (npr. sound-cards ~193 strane); za laptops ~6.300 strana i za components ~295.000 strana.")
lines.append("- eBay count varira po lokaciji/proxy izlazu; brojevi su aproksimativni.")

out = BASE / "data" / "ebay_coverage_report.md"
out.write_text("\n".join(lines) + "\n", encoding="utf-8")
print(out)
