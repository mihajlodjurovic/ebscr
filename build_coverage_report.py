import csv
import json
from collections import Counter, defaultdict
from pathlib import Path

BASE = Path(__file__).resolve().parent
catalog = json.loads((BASE / "ebay_tech_categories.json").read_text(encoding="utf-8"))["categories"]
counts = json.loads((BASE / "data" / "ebay_category_counts.json").read_text(encoding="utf-8"))
retry = json.loads((BASE / "data" / "ebay_category_counts_retry.json").read_text(encoding="utf-8"))
for slug, data in retry.items():
    if data.get("count"):
        counts[slug] = data

rows = [
    json.loads(line)
    for line in (BASE / "data" / "ebay_tech_all.jsonl").read_text(encoding="utf-8").splitlines()
    if line.strip()
]
extracted = Counter(row["category"] for row in rows)
pages = defaultdict(set)
for row in rows:
    pages[row["category"]].add(row.get("page"))

report = []
for cat in catalog:
    slug = cat["slug"]
    total = (counts.get(slug) or {}).get("count")
    found = extracted.get(slug, 0)
    pages_seen = max(1, len(pages.get(slug, set()))) if found else 0
    per_page = round(found / pages_seen, 1) if pages_seen else 0
    coverage = round(found * 100 / total, 4) if total else None
    pages_for_100 = round(total / per_page) if total and per_page else None
    hours_for_100 = round(pages_for_100 * 8 / 3600, 1) if pages_for_100 else None
    report.append(
        {
            "slug": slug,
            "name": cat["name"],
            "group": cat["group"],
            "extracted": found,
            "pages_seen": pages_seen,
            "items_per_page": per_page,
            "ebay_total": total,
            "coverage_percent": coverage,
            "pages_needed_for_100pct": pages_for_100,
            "hours_needed_at_8s_page": hours_for_100,
            "count_status": "ok" if total else "not exposed / blocked",
        }
    )

report.sort(key=lambda r: (r["ebay_total"] if r["ebay_total"] else -1), reverse=True)
(BASE / "data" / "ebay_coverage_report.json").write_text(
    json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8"
)
with (BASE / "data" / "ebay_coverage_report.csv").open("w", newline="", encoding="utf-8") as fh:
    writer = csv.DictWriter(fh, fieldnames=list(report[0].keys()))
    writer.writeheader()
    writer.writerows(report)

print("slug,extracted,pages,per_page,ebay_total,coverage_pct,pages_for_100")
for r in report:
    print(
        f"{r['slug']},{r['extracted']},{r['pages_seen']},{r['items_per_page']},"
        f"{r['ebay_total']},{r['coverage_percent']},{r['pages_needed_for_100pct']}"
    )
