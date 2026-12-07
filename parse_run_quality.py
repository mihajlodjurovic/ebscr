import argparse
import json
import re
from collections import defaultdict
from pathlib import Path

parser = argparse.ArgumentParser(description="Parse a scraper run log into per-category quality stats")
parser.add_argument("--log", required=True, help="Path to the captured stdout log")
parser.add_argument("--out", default="data/ebay_run_quality.json")
args = parser.parse_args()

LOG = Path(args.log)
BASE = Path(__file__).resolve().parent

success_re = re.compile(r"^\[([\w-]+) p(\d+)\] raw=(\d+) new=(\d+) total=(\d+) attempts=(\d+)")
recovered_re = re.compile(r"^\[([\w-]+) p(\d+)\] recovered via .* raw=(\d+) new=(\d+) total=(\d+)")
failure_re = re.compile(r"^\[([\w-]+) p(\d+)\] (error|challenge|empty) attempts=(\d+)")
done_re = re.compile(r"^\[([\w-]+)\] done pages=(\d+) with_items=(\d+) new=(\d+) last_page=(\S+) elapsed=([\d.]+)s")

events = defaultdict(dict)
done = {}
for line in LOG.read_text(encoding="utf-8", errors="replace").splitlines():
    line = line.strip()
    m = success_re.match(line)
    if m:
        slug, page, raw, new, total, attempts = m.groups()
        event = events[slug].setdefault(int(page), {"failure": 0, "recovered": 0})
        event.update(raw=int(raw), new=int(new), attempts=int(attempts), success=True)
        continue
    m = recovered_re.match(line)
    if m:
        slug, page, raw, new, total = m.groups()
        event = events[slug].setdefault(int(page), {"failure": 0, "recovered": 0})
        event.update(raw=int(raw), new=int(new), success=True, recovered=event["recovered"] + 1)
        continue
    m = failure_re.match(line)
    if m:
        slug, page, kind, attempts = m.groups()
        event = events[slug].setdefault(int(page), {"failure": 0, "recovered": 0})
        event["failure"] += 1
        event["failure_kind"] = kind
        event["attempts"] = int(attempts)
        continue
    m = done_re.match(line)
    if m:
        slug, pages, with_items, new, last_page, elapsed = m.groups()
        done[slug] = {
            "pages": int(pages),
            "with_items": int(with_items),
            "new": int(new),
            "last_page": last_page,
            "elapsed": float(elapsed),
        }

report = {}
for slug, page_events in events.items():
    attempted = len(page_events)
    successes = [e for e in page_events.values() if e.get("success")]
    raw_total = sum(e.get("raw", 0) for e in successes)
    failures = sum(e.get("failure", 0) for e in page_events.values())
    recovered = sum(e.get("recovered", 0) for e in page_events.values())
    report[slug] = {
        "pages_attempted": attempted,
        "pages_success": len(successes),
        "success_rate": round(len(successes) * 100 / attempted, 1) if attempted else 0,
        "raw_items": raw_total,
        "avg_raw_per_success": round(raw_total / len(successes), 1) if successes else 0,
        "failure_events": failures,
        "recovered": recovered,
        "done": done.get(slug),
    }

out = Path(args.out)
if not out.is_absolute():
    out = BASE / out
out.parent.mkdir(parents=True, exist_ok=True)
out.write_text(json.dumps(report, ensure_ascii=False, indent=2), encoding="utf-8")
print("slug,attempted,success,success_rate,avg_raw,failures,recovered,new")
for slug, data in sorted(report.items(), key=lambda item: -item[1]["avg_raw_per_success"]):
    print(
        f"{slug},{data['pages_attempted']},{data['pages_success']},{data['success_rate']},"
        f"{data['avg_raw_per_success']},{data['failure_events']},{data['recovered']},"
        f"{data['done']['new'] if data['done'] else ''}"
    )
