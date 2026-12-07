#!/usr/bin/env python3
"""Universal Playwright scraper for eBay technology listing pages.

Change the URL (or pick a category from ebay_tech_categories.json) and the same
scraper works for laptops, desktops, GPUs, phones, cameras, consoles, etc.

Design choices:
- one browser page at a time, never parallel page requests;
- a polite delay with jitter between pages;
- retries only for transient eBay Error Pages;
- optional proxy rotation with cooldown, and direct fallback;
- stops after a configurable run of empty pages;
- extracts url + title; descriptions are left null because eBay blocks item
  detail pages aggressively.

No stealth plugins, no CAPTCHA solving, no header spoofing.
"""

from __future__ import annotations

import argparse
import json
import os
import random
import re
import time
from dataclasses import dataclass
from datetime import UTC, datetime
from pathlib import Path
from urllib.parse import parse_qsl, quote, unquote, urlparse, urlsplit, urlunsplit

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
DEFAULT_CATALOG = BASE_DIR / "ebay_tech_categories.json"
DEFAULT_UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36"
)
ITEM_RE = re.compile(r"/itm/(\d+)")
BLOCK_PHRASES = (
    "Pardon Our Interruption",
    "Checking your browser",
    "Press & Hold",
    "Access Denied",
    "captcha",
)
BAD_TITLES = (
    "Shop on eBay",
    "Opens in a new window",
    "Learn more",
    "Feedback",
    "Sign in",
    "Register",
)


# ─────────────────────────── URL helpers ───────────────────────────
def canonical_item(url: str) -> str | None:
    match = ITEM_RE.search(url or "")
    return f"https://www.ebay.com/itm/{match.group(1)}" if match else None


def page_url(base: str, page: int) -> str:
    """Set ?_pgn=N, drop rt/rt=nc (eBay returns an Error Page with rt=nc)."""
    parts = urlsplit(base)
    query = [
        (key, value)
        for key, value in parse_qsl(parts.query, keep_blank_values=True)
        if key.lower() not in {"rt", "_pgn"}
    ]
    if page > 1:
        query.append(("_pgn", str(page)))
    return urlunsplit((parts.scheme, parts.netloc, parts.path, urlencode(query), ""))


def urlencode(pairs: list[tuple[str, str]]) -> str:
    from urllib.parse import urlencode as _urlencode

    return _urlencode(pairs, doseq=True)


def clean_title(text: str) -> str:
    text = " ".join((text or "").split())
    for prefix in ("New Listing", "SPONSORED", "Sponsored", "Top Rated Plus"):
        if text.startswith(prefix):
            text = text[len(prefix) :].strip()
    return text[:300]


# ─────────────────────────── proxies ───────────────────────────
def _proxy_from_object(item: dict) -> str | None:
    server = item.get("server") or item.get("proxy") or item.get("url")
    if not server and item.get("host"):
        scheme = item.get("scheme", "http")
        port = item.get("port")
        server = f"{scheme}://{item['host']}:{port}" if port else f"{scheme}://{item['host']}"
    if not server:
        return None
    if "://" not in server:
        server = f"http://{server}"
    username = item.get("username") or item.get("user")
    password = item.get("password") or item.get("pass")
    if username and password and "@" not in server:
        scheme, _, rest = server.partition("://")
        return f"{scheme}://{quote(str(username))}:{quote(str(password))}@{rest}"
    return server


def _proxy_from_line(line: str) -> str | None:
    line = line.strip().strip("[](),;\"' \t")
    if not line or line.startswith("#"):
        return None
    if "://" in line:
        return line
    parts = line.split(":")
    if len(parts) == 4:
        host, port, user, password = parts
        return f"http://{quote(user)}:{quote(password)}@{host}:{port}"
    if len(parts) == 2:
        return f"http://{parts[0]}:{parts[1]}"
    return None


def parse_proxies(raw: str | list | None) -> list[str]:
    if not raw:
        return []
    if isinstance(raw, str):
        text = raw.strip()
        if not text:
            return []
        try:
            raw = json.loads(text)
        except json.JSONDecodeError:
            raw = [chunk for line in text.splitlines() for chunk in line.split(",")]
    if isinstance(raw, dict):
        raw = raw.get("proxies") or raw.get("list") or []
    proxies: list[str] = []
    for item in raw:
        url = _proxy_from_object(item) if isinstance(item, dict) else _proxy_from_line(str(item))
        if url and url not in proxies:
            proxies.append(url)
    return proxies


def mask_proxy(url: str | None) -> str:
    if not url or "@" not in url:
        return url or "direct"
    scheme, _, rest = url.partition("://")
    _, _, host = rest.rpartition("@")
    return f"{scheme}://***@{host}"


def playwright_proxy(url: str | None) -> dict[str, str] | None:
    if not url:
        return None
    parsed = urlparse(url)
    server = f"{parsed.scheme or 'http'}://{parsed.hostname}"
    if parsed.port:
        server += f":{parsed.port}"
    config = {"server": server}
    if parsed.username:
        config["username"] = unquote(parsed.username)
        config["password"] = unquote(parsed.password or "")
    return config


@dataclass
class ProxyState:
    url: str
    failures: int = 0
    consecutive: int = 0
    cooldown_until: float = 0.0
    last_used: float = 0.0


class ProxyPool:
    """Least-failing, least-recently-used proxy with a cooldown."""

    def __init__(self, proxies: list[str], cooldown: float = 180.0, blacklist_after: int = 5):
        self.states = [ProxyState(url) for url in dict.fromkeys(proxies)]
        self.cooldown = cooldown
        self.blacklist_after = blacklist_after

    def __len__(self) -> int:
        return len(self.states)

    def pick(self) -> str | None:
        now = time.time()
        usable = [
            state
            for state in self.states
            if state.cooldown_until <= now and state.failures < self.blacklist_after
        ]
        if not usable:
            return None
        usable.sort(key=lambda state: (state.failures, state.last_used))
        state = usable[0]
        state.last_used = now
        return state.url

    def report(self, url: str | None, ok: bool) -> None:
        if not url:
            return
        for state in self.states:
            if state.url != url:
                continue
            if ok:
                state.failures = max(0, state.failures - 1)
                state.consecutive = 0
                state.cooldown_until = 0.0
            else:
                state.failures += 1
                state.consecutive += 1
                state.cooldown_until = time.time() + self.cooldown
            return


# ─────────────────────────── mongo sink ───────────────────────────
class MongoSink:
    """Upsert rows by URL, keeping every category the item appeared in."""

    def __init__(self, uri: str, database: str, collection: str, batch_size: int = 200):
        from pymongo import MongoClient, UpdateOne

        self._update_one = UpdateOne
        self.client = MongoClient(
            uri,
            serverSelectionTimeoutMS=15000,
            connectTimeoutMS=15000,
        )
        self.client.admin.command("ping")
        self.collection = self.client[database][collection]
        self.collection.create_index("url", unique=True)
        self.collection.create_index("category")
        self.collection.create_index("categories")
        self.batch_size = max(1, batch_size)
        self.buffer = []
        self.upserted = 0
        self.modified = 0
        self.matched = 0
        self.write_errors = 0
        self.database = database
        self.collection_name = collection

    def add(self, row: dict) -> None:
        now = datetime.now(UTC)
        document = {
            "url": row["url"],
            "title": row["title"],
            "description": row.get("description"),
            "source": row.get("source"),
            "category": row.get("category"),
            "last_category": row.get("category"),
            "last_page": row.get("page"),
            "scraped_at": row.get("scraped_at"),
            "last_seen": now,
        }
        update = {
            "$set": document,
            "$addToSet": {
                "categories": row.get("category"),
                "category_names": row.get("category_name"),
            },
            "$setOnInsert": {"first_seen": now},
        }
        self.buffer.append(self._update_one({"url": row["url"]}, update, upsert=True))
        if len(self.buffer) >= self.batch_size:
            self.flush()

    def flush(self) -> None:
        if not self.buffer:
            return
        from pymongo.errors import BulkWriteError

        try:
            result = self.collection.bulk_write(self.buffer, ordered=False)
            self.upserted += result.upserted_count
            self.modified += result.modified_count
            self.matched += result.matched_count
        except BulkWriteError as exc:
            details = exc.details or {}
            self.upserted += details.get("nUpserted", 0)
            self.modified += details.get("nModified", 0)
            self.matched += details.get("nMatched", 0)
            errors = details.get("writeErrors") or []
            self.write_errors += len(errors)
            if errors:
                print(f"[mongo] {len(errors)} duplicate/write errors ignored", flush=True)
        except Exception as exc:  # noqa: BLE001 - report but keep scraping
            print(f"[mongo] flush failed: {type(exc).__name__}: {str(exc)[:200]}", flush=True)
        finally:
            self.buffer.clear()

    def stats(self) -> dict:
        return {
            "database": self.database,
            "collection": self.collection_name,
            "upserted": self.upserted,
            "modified": self.modified,
            "matched": self.matched,
            "write_errors": self.write_errors,
            "pending": len(self.buffer),
        }

    def close(self) -> None:
        self.flush()
        self.client.close()


# ─────────────────────────── browser ───────────────────────────
def make_context(browser, proxy: str | None, headed: bool):
    return browser.new_context(
        user_agent=DEFAULT_UA,
        locale="en-US",
        viewport={"width": 1366, "height": 900},
        proxy=playwright_proxy(proxy),
    )


def warmup(page, timeout_ms: int) -> None:
    try:
        page.goto("https://www.ebay.com/", wait_until="domcontentloaded", timeout=timeout_ms)
        page.wait_for_timeout(2000)
    except Exception:
        pass


def extract_page(page) -> dict:
    page.wait_for_timeout(2500)
    for _ in range(2):
        page.mouse.wheel(0, 4500)
        page.wait_for_timeout(900)
    return page.evaluate(
        """(badTitles) => {
            const seen = new Map();
            for (const a of document.querySelectorAll('a[href*="/itm/"]')) {
                const text = (a.innerText || '').trim().replace(/\\s+/g, ' ');
                if (text.length < 8) continue;
                if (badTitles.some(b => text.startsWith(b))) continue;
                const href = a.href;
                if (!seen.has(href)) seen.set(href, text.slice(0, 300));
            }
            const body = document.body ? document.body.innerText : '';
            return {
                title: document.title,
                url: location.href,
                body: body.slice(0, 600),
                items: [...seen.entries()].map(([href, title]) => ({href, title})),
                error: body.includes('Something went wrong') || document.title.includes('Error Page'),
                challenge: ['Pardon Our Interruption', 'Checking your browser', 'Press & Hold', 'Access Denied', 'captcha']
                    .some(p => body.includes(p))
            };
        }""",
        list(BAD_TITLES),
    )


def load_with_retries(page, url: str, args) -> dict:
    data = {"items": [], "body": "", "error": False, "challenge": False, "attempts": 0, "title": ""}
    for attempt in range(1, args.retries + 1):
        data["attempts"] = attempt
        try:
            page.goto(url, wait_until="domcontentloaded", timeout=args.timeout * 1000)
            data.update(extract_page(page))
            if data["items"]:
                return data
            if data["challenge"]:
                return data
        except PlaywrightTimeout as exc:
            data["body"] = f"timeout: {exc}"
        except Exception as exc:  # noqa: BLE001 - retry any browser error
            data["body"] = f"{type(exc).__name__}: {exc}"
        if attempt < args.retries:
            time.sleep(args.delay + random.uniform(0, args.jitter))
    return data


def process_items(
    items: list[dict],
    seen: set[str],
    category_slug: str,
    category_name: str,
    page_number: int,
    handle,
    sink: MongoSink | None = None,
) -> int:
    added = 0
    for item in items:
        url = canonical_item(item.get("href", ""))
        title = clean_title(item.get("title", ""))
        if not url or not title or url in seen:
            continue
        row = {
            "url": url,
            "title": title,
            "description": None,
            "category": category_slug,
            "category_name": category_name,
            "page": page_number,
            "source": "ebay.com",
            "scraped_at": datetime.now(UTC).isoformat(),
        }
        handle.write(json.dumps(row, ensure_ascii=False) + "\n")
        if sink:
            sink.add(row)
        seen.add(url)
        added += 1
    return added


# ─────────────────────────── job runner ───────────────────────────
def run_job(
    browser,
    job: tuple[str, str, str],
    args,
    seen: set[str],
    handle,
    pool: ProxyPool,
    sink: MongoSink | None = None,
) -> dict:
    slug, name, base = job
    started = time.perf_counter()
    proxy = pool.pick()
    context = make_context(browser, proxy, args.headed)
    page = context.new_page()
    if not args.no_warmup:
        warmup(page, args.timeout * 1000)

    print(f"\n[{slug}] {name}\n[{slug}] proxy={mask_proxy(proxy)}", flush=True)
    stats = {
        "slug": slug,
        "name": name,
        "url": base,
        "pages_checked": 0,
        "pages_with_items": 0,
        "items_added": 0,
        "last_page_with_items": None,
        "errors": 0,
        "rotations": 0,
    }
    empty_streak = 0
    page_number = args.start_page
    if args.max_pages > 0:
        stop_at = min(args.start_page + args.max_pages - 1, args.hard_max)
    else:
        stop_at = args.hard_max

    try:
        while page_number <= stop_at:
            target = page_url(base, page_number)
            data = load_with_retries(page, target, args)
            stats["pages_checked"] += 1

            if data["items"]:
                added = process_items(data["items"], seen, slug, name, page_number, handle, sink)
                handle.flush()
                stats["pages_with_items"] += 1
                stats["items_added"] += added
                stats["last_page_with_items"] = page_number
                pool.report(proxy, True)
                empty_streak = 0
                print(
                    f"[{slug} p{page_number}] raw={len(data['items'])} new={added} "
                    f"total={len(seen)} attempts={data['attempts']}",
                    flush=True,
                )
                page_number += 1
                time.sleep(args.delay + random.uniform(0, args.jitter))
                continue

            stats["errors"] += 1
            pool.report(proxy, False)
            reason = "challenge" if data["challenge"] else "error" if data["error"] else "empty"
            print(
                f"[{slug} p{page_number}] {reason} attempts={data['attempts']} — rotating",
                flush=True,
            )

            rotated = False
            for _ in range(args.max_proxy_rotations if len(pool) else 0):
                context.close()
                proxy = pool.pick()
                context = make_context(browser, proxy, args.headed)
                page = context.new_page()
                if not args.no_warmup:
                    warmup(page, args.timeout * 1000)
                retry = load_with_retries(page, target, args)
                stats["rotations"] += 1
                if retry["items"]:
                    added = process_items(retry["items"], seen, slug, name, page_number, handle, sink)
                    handle.flush()
                    stats["pages_with_items"] += 1
                    stats["items_added"] += added
                    stats["last_page_with_items"] = page_number
                    pool.report(proxy, True)
                    empty_streak = 0
                    rotated = True
                    print(
                        f"[{slug} p{page_number}] recovered via {mask_proxy(proxy)} "
                        f"raw={len(retry['items'])} new={added} total={len(seen)}",
                        flush=True,
                    )
                    break
                pool.report(proxy, False)

            if rotated:
                page_number += 1
                time.sleep(args.delay + random.uniform(0, args.jitter))
                continue

            empty_streak += 1
            if empty_streak >= args.empty_streak:
                print(
                    f"[{slug}] stopping after {empty_streak} consecutive empty pages.",
                    flush=True,
                )
                break
            page_number += 1
            time.sleep(args.delay + random.uniform(0, args.jitter))
    finally:
        context.close()

    stats["elapsed_seconds"] = round(time.perf_counter() - started, 1)
    print(
        f"[{slug}] done pages={stats['pages_checked']} with_items={stats['pages_with_items']} "
        f"new={stats['items_added']} last_page={stats['last_page_with_items']} "
        f"elapsed={stats['elapsed_seconds']}s",
        flush=True,
    )
    return stats


# ─────────────────────────── CLI ───────────────────────────
def load_catalog(path: Path) -> list[dict]:
    data = json.loads(path.read_text(encoding="utf-8"))
    categories = data.get("categories") if isinstance(data, dict) else data
    if not isinstance(categories, list):
        raise SystemExit(f"Invalid catalog: {path}")
    return categories


def select_jobs(args, catalog: list[dict]) -> list[tuple[str, str, str]]:
    by_slug = {item["slug"]: item for item in catalog}
    jobs: list[tuple[str, str, str]] = []
    if args.all:
        # Specific leaf categories first, broad umbrella categories last, so an
        # item is labelled with its precise category rather than "Electronics".
        broad = {"electronics-all", "computers-all", "phones-all", "components"}
        ordered = sorted(
            catalog,
            key=lambda item: (item["slug"] in broad, item["group"], item["name"]),
        )
        jobs.extend((item["slug"], item["name"], item["url"]) for item in ordered)
    for slug in args.category:
        if slug not in by_slug:
            raise SystemExit(f"Unknown category '{slug}'. Use --list.")
        item = by_slug[slug]
        jobs.append((item["slug"], item["name"], item["url"]))
    for index, url in enumerate(args.url, 1):
        jobs.append((f"custom-{index}", f"Custom URL {index}", url))
    # de-duplicate jobs by URL while keeping the first label
    unique: list[tuple[str, str, str]] = []
    seen_urls: set[str] = set()
    for job in jobs:
        if job[2] in seen_urls:
            continue
        seen_urls.add(job[2])
        unique.append(job)
    return unique


def main() -> int:
    parser = argparse.ArgumentParser(
        description="Universal eBay technology scraper (Playwright, polite, optional proxies)"
    )
    parser.add_argument("--url", action="append", default=[], help="Any eBay listing/search URL; repeatable")
    parser.add_argument("--category", action="append", default=[], help="Category slug from the catalog; repeatable")
    parser.add_argument("--all", action="store_true", help="Run every category in the catalog")
    parser.add_argument("--list", action="store_true", help="List catalog categories and exit")
    parser.add_argument("--catalog", default=str(DEFAULT_CATALOG))
    parser.add_argument("--out", default="ebay_tech.jsonl")
    parser.add_argument("--summary", default="")
    parser.add_argument("--append", action="store_true", help="Append to --out and skip URLs already there")
    parser.add_argument("--start-page", type=int, default=1)
    parser.add_argument("--max-pages", type=int, default=0, help="0 = until empty (capped by --hard-max)")
    parser.add_argument("--hard-max", type=int, default=100)
    parser.add_argument("--empty-streak", type=int, default=5)
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument("--delay", type=float, default=5.0, help="Seconds between pages")
    parser.add_argument("--jitter", type=float, default=1.5)
    parser.add_argument("--timeout", type=float, default=45.0, help="Per page load timeout in seconds")
    parser.add_argument("--proxies", default="", help="Proxy file/JSON/list; omit for direct")
    parser.add_argument("--max-proxy-rotations", type=int, default=2)
    parser.add_argument("--no-warmup", action="store_true", help="Skip the ebay.com homepage warmup")
    parser.add_argument("--headed", action="store_true", help="Show the browser (less detectable, slower)")
    parser.add_argument(
        "--mongo",
        default=os.getenv("MONGO_URI", ""),
        help="MongoDB URI. Rows are upserted by URL; also set MONGO_URI.",
    )
    parser.add_argument("--mongo-db", default="ebay_tech")
    parser.add_argument("--mongo-collection", default="listings")
    parser.add_argument("--mongo-batch", type=int, default=200)
    args = parser.parse_args()

    catalog = load_catalog(Path(args.catalog))
    if args.list:
        current = None
        for item in catalog:
            if item["group"] != current:
                current = item["group"]
                print(f"\n[{current}]")
            print(f"  {item['slug']:<24} {item['name']}")
        return 0

    jobs = select_jobs(args, catalog)
    if not jobs:
        parser.error("Choose --category, --url or --all. Use --list to see the catalog.")
    if args.all:
        print(
            f"Running all {len(jobs)} categories. This is large; use --max-pages to cap it.",
            flush=True,
        )

    proxy_raw = args.proxies
    proxy_path = Path(args.proxies) if args.proxies else None
    if proxy_path and proxy_path.exists() and proxy_path.is_file():
        proxy_raw = proxy_path.read_text(encoding="utf-8")
    proxy_list = parse_proxies(proxy_raw) if proxy_raw else []
    pool = ProxyPool(proxy_list)
    sink = None
    if args.mongo:
        try:
            sink = MongoSink(
                args.mongo,
                args.mongo_db,
                args.mongo_collection,
                batch_size=args.mongo_batch,
            )
        except Exception as exc:  # noqa: BLE001 - fail before scraping
            raise SystemExit(
                f"MongoDB connection failed: {type(exc).__name__}: {str(exc)[:300]}"
            ) from None
    print(
        f"Jobs={len(jobs)} proxies={len(pool)} delay={args.delay}s "
        f"retries={args.retries} headless={not args.headed} "
        f"mongo={args.mongo_db + '.' + args.mongo_collection if sink else 'off'}",
        flush=True,
    )

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    seen: set[str] = set()
    if args.append and out_path.exists():
        for line in out_path.read_text(encoding="utf-8").splitlines():
            try:
                seen.add(json.loads(line)["url"])
            except (ValueError, KeyError, TypeError):
                continue
        print(f"Resume: {len(seen)} existing URLs", flush=True)

    started = time.perf_counter()
    category_stats: list[dict] = []
    mode = "a" if args.append else "w"
    with out_path.open(mode, encoding="utf-8") as handle:
        with sync_playwright() as p:
            browser = p.chromium.launch(headless=not args.headed)
            try:
                for job in jobs:
                    category_stats.append(run_job(browser, job, args, seen, handle, pool, sink))
            finally:
                browser.close()
                if sink:
                    sink.close()

    elapsed = round(time.perf_counter() - started, 1)
    summary = {
        "generated_at": datetime.now(UTC).isoformat(),
        "output": str(out_path),
        "jobs": len(jobs),
        "items_total": len(seen),
        "items_added": sum(item["items_added"] for item in category_stats),
        "elapsed_seconds": elapsed,
        "delay_seconds": args.delay,
        "proxies": len(pool),
        "headless": not args.headed,
        "mongo": sink.stats() if sink else None,
        "categories": category_stats,
        "args": {
            "start_page": args.start_page,
            "max_pages": args.max_pages,
            "hard_max": args.hard_max,
            "empty_streak": args.empty_streak,
            "retries": args.retries,
        },
    }
    summary_path = Path(args.summary) if args.summary else out_path.with_suffix(".summary.json")
    summary_path.write_text(json.dumps(summary, ensure_ascii=False, indent=2), encoding="utf-8")
    print(
        f"\n[done] jobs={len(jobs)} items_total={len(seen)} "
        f"items_added={summary['items_added']} elapsed={elapsed}s",
        flush=True,
    )
    print(f"Output: {out_path}\nSummary: {summary_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
