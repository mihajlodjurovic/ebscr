#!/usr/bin/env python3
"""Read eBay's own result count for every category in the tech catalog."""

from __future__ import annotations

import argparse
import json
import re
import time
from pathlib import Path
from urllib.parse import urlparse

from playwright.sync_api import TimeoutError as PlaywrightTimeout
from playwright.sync_api import sync_playwright

BASE_DIR = Path(__file__).resolve().parent
CATALOG = BASE_DIR / "ebay_tech_categories.json"
UA = (
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
    "(KHTML, like Gecko) Chrome/158.0.0.0 Safari/537.36"
)
BLOCK = ("Pardon Our Interruption", "Checking your browser", "Press & Hold", "Access Denied", "captcha")


def load_proxies(path: str) -> list[str]:
    if not path:
        return []
    raw = Path(path).read_text(encoding="utf-8")
    try:
        data = json.loads(raw)
    except json.JSONDecodeError:
        data = [line.strip() for line in raw.splitlines() if line.strip()]
    if isinstance(data, dict):
        data = data.get("proxies") or data.get("list") or []
    result = []
    for item in data:
        if isinstance(item, dict):
            url = item.get("url") or item.get("server")
            if not url and item.get("host"):
                port = f":{item['port']}" if item.get("port") else ""
                url = f"http://{item['host']}{port}"
            if url and "://" not in url:
                url = f"http://{url}"
            if url and item.get("username") and item.get("password") and "@" not in url:
                scheme, _, rest = url.partition("://")
                url = f"{scheme}://{item['username']}:{item['password']}@{rest}"
            if url:
                result.append(url)
        else:
            line = str(item).strip().strip("[](),;\"'")
            if not line or line.startswith("#"):
                continue
            if "://" not in line:
                parts = line.split(":")
                if len(parts) == 4:
                    line = f"http://{parts[2]}:{parts[3]}@{parts[0]}:{parts[1]}"
                elif len(parts) == 2:
                    line = f"http://{parts[0]}:{parts[1]}"
            if "://" not in line:
                continue
            result.append(line)
    return list(dict.fromkeys(result))


def proxy_config(url: str) -> dict:
    p = urlparse(url)
    cfg = {"server": f"{p.scheme or 'http'}://{p.hostname}:{p.port}"}
    if p.username:
        cfg["username"] = p.username
        cfg["password"] = p.password or ""
    return cfg


def parse_count(text: str) -> int | None:
    if not text:
        return None
    match = re.search(r"([\d][\d,.\s]*)", text)
    if not match:
        return None
    digits = re.sub(r"\D", "", match.group(1))
    return int(digits) if digits else None


def load_category(page, url: str, timeout_ms: int) -> dict:
    page.goto(url, wait_until="domcontentloaded", timeout=timeout_ms)
    page.wait_for_timeout(3500)
    data = page.evaluate(
        """() => {
            const countEl = document.querySelector('.brw-controls__count, [class*="brw-controls__count"]');
            const body = document.body ? document.body.innerText : '';
            const lines = body.split('\\n').map(x => x.trim()).filter(Boolean);
            const countLine = lines.find(x => /results?|találat|ergebnisse|résultats|risultati|resultados|resultaten/i.test(x));
            return {
                title: document.title,
                url: location.href,
                countText: countEl ? countEl.innerText.trim() : null,
                countLine: countLine || null,
                error: body.includes('Something went wrong') || document.title.includes('Error Page'),
                challenge: ['Pardon Our Interruption', 'Checking your browser', 'Press & Hold', 'Access Denied', 'captcha'].some(x => body.includes(x))
            };
        }"""
    )
    data["count"] = parse_count(data.get("countText") or data.get("countLine") or "")
    return data


def main() -> int:
    parser = argparse.ArgumentParser()
    parser.add_argument("--catalog", default=str(CATALOG))
    parser.add_argument("--out", default=str(BASE_DIR / "data" / "ebay_category_counts.json"))
    parser.add_argument("--proxies", default="")
    parser.add_argument("--delay", type=float, default=4.0)
    parser.add_argument("--retries", type=int, default=3)
    parser.add_argument("--timeout", type=int, default=45)
    parser.add_argument("--limit", type=int, default=0)
    parser.add_argument("--category", action="append", default=[])
    args = parser.parse_args()

    categories = json.loads(Path(args.catalog).read_text(encoding="utf-8"))["categories"]
    if args.category:
        wanted = set(args.category)
        categories = [item for item in categories if item["slug"] in wanted]
    if args.limit:
        categories = categories[: args.limit]
    proxies = load_proxies(args.proxies)
    print(f"categories={len(categories)} proxies={len(proxies)}", flush=True)

    results = {}
    with sync_playwright() as p:
        browser = p.chromium.launch(headless=True)
        proxy_index = 0
        context = None
        page = None

        def new_session():
            nonlocal context, page, proxy_index
            proxy = proxies[proxy_index % len(proxies)] if proxies else None
            proxy_index += 1
            context = browser.new_context(
                user_agent=UA,
                locale="en-US",
                viewport={"width": 1366, "height": 900},
                proxy=proxy_config(proxy) if proxy else None,
            )
            page = context.new_page()
            page.goto("https://www.ebay.com/", wait_until="domcontentloaded", timeout=args.timeout * 1000)
            page.wait_for_timeout(1800)
            return proxy

        proxy = new_session()
        for index, category in enumerate(categories, 1):
            slug = category["slug"]
            url = category["url"]
            result = None
            for attempt in range(1, args.retries + 1):
                try:
                    data = load_category(page, url, args.timeout * 1000)
                    if data.get("count") and not data.get("error") and not data.get("challenge"):
                        result = data
                        break
                    result = data
                except PlaywrightTimeout as exc:
                    result = {"error": True, "count": None, "body": f"timeout: {exc}"}
                except Exception as exc:  # noqa: BLE001
                    result = {"error": True, "count": None, "body": f"{type(exc).__name__}: {exc}"}
                if attempt < args.retries:
                    time.sleep(args.delay)
            if not result or not result.get("count"):
                # rotate to the next proxy and retry the category once
                try:
                    context.close()
                except Exception:
                    pass
                proxy = new_session()
                try:
                    result = load_category(page, url, args.timeout * 1000)
                except Exception as exc:  # noqa: BLE001
                    result = {"error": True, "count": None, "body": f"{type(exc).__name__}: {exc}"}
            results[slug] = result
            print(
                f"[{index}/{len(categories)}] {slug}: count={result.get('count')} "
                f"text={result.get('countText') or result.get('countLine')!r} "
                f"error={result.get('error')} proxy={proxy.split('@')[-1] if proxy else 'direct'}",
                flush=True,
            )
            time.sleep(args.delay)

        browser.close()

    out_path = Path(args.out)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(json.dumps(results, ensure_ascii=False, indent=2), encoding="utf-8")
    print(f"wrote {out_path}", flush=True)
    return 0


if __name__ == "__main__":
    raise SystemExit(main())
