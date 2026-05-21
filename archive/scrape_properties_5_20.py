#!/usr/bin/env python3
"""
Targeted scraper: properties 5-20, Melbourne VIC 3000 (apartments for rent)
Key principle: mimics the EXACT navigation pattern of the original working scraper
(domain_scraper_chrome.py) to avoid Akamai detection.
- Anti-detection: batch restarts every 4 props, randomized window sizes, 6-10s delays
Output: /Users/macbookair/Desktop/Domain/data/round_20260520_094206/property_5/ .. property_20/
"""

import asyncio
import random
import re
import json
import traceback
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright

# ============================================================
# Configuration
# ============================================================
AREA = "melbourne-vic-3000"
STATE_SHORT = AREA.split("-")[-2]   # "vic"
STATE_UPPER = STATE_SHORT.upper()    # "VIC"
POSTCODE = AREA.split("-")[-1]       # "3000"
AREA_SIMPLE = AREA.rsplit("-", 2)[0] # "melbourne"

BASE_URL = "https://www.domain.com.au"
FILTER_URL = f"{BASE_URL}/rent/{AREA}/?ptype=apartment-unit-flat,block-of-units,new-apartments,pent-house&excludedeposittaken=1"
OUTPUT_DIR = Path("/Users/macbookair/Desktop/Domain/data/round_20260520_094206")
CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
CHROME_PROFILE = str(Path("/Users/macbookair/Desktop/Domain/data/chrome_profile").absolute())

# Window sizes for each batch
WINDOW_SIZES = [
    {"width": 1920, "height": 1080},
    {"width": 1440, "height": 900},
    {"width": 1680, "height": 1050},
    {"width": 1366, "height": 768},
]

SESSION = requests.Session()
SESSION.headers.update({
    "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
})


# ============================================================
# Utilities
# ============================================================
def is_valid_property_image(url):
    if not url:
        return False
    invalid = ["icon", "logo", "map", "badge", "verified", "star", "rating",
               "placeholder", "static/media", "avatar", "agent", "agency"]
    lower = url.lower()
    if any(p in lower for p in invalid):
        return False
    valid = ["domainstatic.com.au", "domain.com.au", "au.realestate.com.au"]
    return any(d in lower for d in valid)


def download_image(url, dest_path):
    try:
        resp = SESSION.get(url, timeout=30)
        resp.raise_for_status()
        ct = resp.headers.get("content-type", "")
        if not ct.startswith("image/"):
            return False
        if "webp" in ct:
            dest_path = dest_path.with_suffix(".webp")
        elif "png" in ct:
            dest_path = dest_path.with_suffix(".png")
        elif "jpeg" in ct or "jpg" in ct:
            dest_path = dest_path.with_suffix(".jpg")
        else:
            dest_path = dest_path.with_suffix(".jpg")
        dest_path.write_bytes(resp.content)
        return True
    except Exception as e:
        return False


def extract_urls_from_html(html_content):
    urls = []
    soup = BeautifulSoup(html_content, "html.parser")
    for link in soup.find_all("a", href=True):
        href = link["href"]
        skip = ["/rent/", "/sale/", "/advice/", "/news/", "/property-profile",
                "/real-estate-", "/group/", "/new-homes", "/auction-",
                "/research/", "/living/", "/owners", "/rural", "/app/",
                "/landing/", "/house-and-land", "page=", "?ptype=",
                "/inspection-times", "displaymap", "topspot"]
        if any(s in href for s in skip):
            continue
        full = urljoin(BASE_URL, href)
        if "domain.com.au" in full and re.search(r"-\d{5,}$", href.split("?")[0]):
            if full not in urls:
                urls.append(full)
    return urls


async def close_popups(page):
    for selector in ["[aria-label='Close']", "[data-testid='close']",
                     "button[class*='close']", "[class*='modal'] button"]:
        try:
            for elem in await page.query_selector_all(selector):
                try:
                    if await elem.is_visible():
                        await elem.click()
                        await asyncio.sleep(0.3)
                except:
                    pass
        except:
            pass


async def nav_with_retry(page, url, label="", max_retries=3):
    """Navigate with retries on connection errors. Returns True if page loaded (not Access Denied)."""
    for attempt in range(max_retries):
        try:
            await page.goto(url, wait_until="domcontentloaded", timeout=60000)
            await asyncio.sleep(4)
            title = await page.title()
            if "Access Denied" in title:
                print(f"  ⚠️  Akamai DENIED ({label}, attempt {attempt+1})")
                if attempt < max_retries - 1:
                    wait = (attempt + 1) * 15
                    print(f"     Waiting {wait}s...")
                    await asyncio.sleep(wait)
                continue
            print(f"  ✓ {label}: {title[:80]}")
            return True
        except Exception as e:
            print(f"  ⚠️  Connection error ({label}, attempt {attempt+1}): {type(e).__name__}")
            if attempt < max_retries - 1:
                await asyncio.sleep(10)
    return False


# ============================================================
# Phase 1: Collect listing URLs (mimics original scraper pattern)
# ============================================================
async def collect_listing_urls(target_count=30):
    """
    EXACT replication of original scraper's navigation pattern:
    1. Visit homepage
    2. Click Rent link for area (or navigate directly)
    3. Apply apartment filter URL
    4. Extract listing URLs
    """
    print("\n" + "=" * 60)
    print("PHASE 1: Collecting listing URLs")
    print("Strategy:  Mimics original scraper navigation pattern")
    print("=" * 60)

    all_urls = []

    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=CHROME_PROFILE,
            headless=False,
            executable_path=CHROME_PATH,
            channel="chrome",
            args=[
                '--start-maximized',
                '--disable-blink-features=AutomationControlled',
            ],
            no_viewport=True,
        )

        page = context.pages[0] if context.pages else await context.new_page()

        try:
            # ---- Step 1: Visit homepage (same as original) ----
            print("\n→ Step 1: Visiting homepage (domain.com.au)")
            ok = await nav_with_retry(page, BASE_URL, "Homepage")
            if not ok:
                print("❌ Cannot access homepage after retries.")
                return []

            # ---- Step 2: Navigate to rent page via click (same as original) ----
            print(f"\n→ Step 2: Navigating to {AREA_SIMPLE.title()} rent page")
            rent_link = await page.query_selector(
                f'a[href*="/rent/{AREA_SIMPLE}-{STATE_SHORT}"]'
            )
            if rent_link:
                href = await rent_link.get_attribute("href")
                print(f"  Found link: {href}")
                await rent_link.evaluate("el => el.click()")
                await page.wait_for_load_state("domcontentloaded", timeout=60000)
                await asyncio.sleep(5)
            else:
                # Fallback: direct navigation
                print(f"  No rent link found, navigating directly...")
                ok = await nav_with_retry(page, f"{BASE_URL}/rent/{AREA}/", "Rent page (direct)")
                if not ok:
                    print("❌ Cannot access rent page.")
                    return []

            title = await page.title()
            current_url = page.url
            print(f"  Title: {title}")
            print(f"  URL: {current_url}")

            if "Access Denied" in title:
                print("❌ Rent page blocked.")
                return []

            # ---- Step 3: Apply filters (same as original) ----
            if "?ptype=" not in current_url:
                print(f"\n→ Step 3: Applying apartment + exclude-deposit-taken filter")
                ok = await nav_with_retry(page, FILTER_URL, "Filtered listings")
                if not ok:
                    print("⚠️  Filter page blocked. Trying unfiltered...")
                    await nav_with_retry(page, f"{BASE_URL}/rent/{AREA}/", "Unfiltered fallback")
                await asyncio.sleep(5)

            await close_popups(page)

            # ---- Step 4: Wait for listing elements (same as original) ----
            print("\n→ Step 4: Waiting for listing cards...")
            try:
                await page.wait_for_selector(
                    f"a[href*='-{STATE_SHORT}-{POSTCODE}-']", timeout=15000
                )
                print("  ✓ Listing cards detected")
            except:
                print("  ⚠️  Listing card selector not found, continuing anyway...")

            await close_popups(page)
            await asyncio.sleep(2)

            # ---- Step 5: Extract from page 1 (already loaded) ----
            print("\n→ Step 5: Extracting URLs from listing pages")

            for page_num in range(1, 10):
                if len(all_urls) >= target_count:
                    break

                if page_num > 1:
                    # Navigate to next page
                    page_url = f"{FILTER_URL}&page={page_num}"
                    print(f"\n→ Page {page_num}: {page_url}")
                    ok = await nav_with_retry(page, page_url, f"Page {page_num}")
                    if not ok:
                        print(f"  ⚠️  Page {page_num} blocked or failed. Stopping.")
                        break
                    await asyncio.sleep(4)
                    await close_popups(page)
                else:
                    print(f"\n→ Page 1: extracting from loaded page")

                html = await page.content()
                page_urls = extract_urls_from_html(html)
                new_urls = [u for u in page_urls if u not in all_urls]
                all_urls.extend(new_urls)
                print(f"  Found {len(new_urls)} new URLs (total: {len(all_urls)})")

                if not page_urls:
                    print("  No listings on this page. Done.")
                    break

                # Pause between pages
                if page_num < 9 and len(all_urls) < target_count:
                    delay = random.uniform(4, 6)
                    print(f"  → Pause {delay:.1f}s...")
                    await asyncio.sleep(delay)

        except Exception as e:
            print(f"  ✗ Error: {e}")
            traceback.print_exc()
        finally:
            await asyncio.sleep(1)
            await context.close()
            print("  Browser closed")

    print(f"\n✓ Total URLs collected: {len(all_urls)}")
    return all_urls


# ============================================================
# Phase 2: Scrape images batch
# ============================================================
async def scrape_batch(prop_urls, start_num, window_size, batch_num):
    total_batches = 4
    end_num = start_num + len(prop_urls) - 1
    print(f"\n{'=' * 60}")
    print(f"BATCH {batch_num + 1}/{total_batches}: Properties {start_num}-{end_num}")
    print(f"Window: {window_size['width']}x{window_size['height']}")
    print(f"{'=' * 60}")

    results = {"success": [], "failed": []}
    total_dl = 0

    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=CHROME_PROFILE,
            headless=False,
            executable_path=CHROME_PATH,
            channel="chrome",
            args=[
                f'--window-size={window_size["width"]},{window_size["height"]}',
                f'--window-position={random.randint(50, 400)},{random.randint(50, 200)}',
                '--disable-blink-features=AutomationControlled',
            ],
            viewport={"width": window_size["width"], "height": window_size["height"]},
        )

        page = context.pages[0] if context.pages else await context.new_page()

        try:
            # Warm up
            print("→ Warm-up: homepage...")
            await nav_with_retry(page, BASE_URL, "Homepage")
            await asyncio.sleep(random.uniform(2, 4))

            for i, prop_url in enumerate(prop_urls):
                prop_num = start_num + i
                print(f"\n  ─{'─' * 48}")
                print(f"  [Property {prop_num}] {prop_url}")

                prop_dir = OUTPUT_DIR / f"property_{prop_num}"

                try:
                    ok = await nav_with_retry(page, prop_url, f"Property {prop_num}")
                    if not ok:
                        results["failed"].append({"num": prop_num, "url": prop_url, "reason": "Akamai/connection"})
                        continue

                    await asyncio.sleep(3)
                    await close_popups(page)

                    # Try gallery
                    gallery = False
                    try:
                        btn = await page.query_selector('button[aria-label="Launch Photos"]')
                        if btn:
                            await btn.click()
                            await asyncio.sleep(2)
                            gallery = True
                            print("    → Gallery opened")
                    except:
                        pass

                    # Collect images
                    image_urls = []
                    prev_count = 0
                    no_new = 0

                    for _ in range(50):
                        html = await page.content()
                        soup = BeautifulSoup(html, "html.parser")

                        for img in soup.find_all("img"):
                            src = img.get("src") or img.get("data-src") or img.get("data-original")
                            alt = img.get("alt", "")
                            if not src or not is_valid_property_image(src):
                                continue
                            if alt and "image" not in alt.lower():
                                continue
                            if re.search(r"/\d{2,3}x\d{2,3}/", src):
                                m = re.search(r"/(\d+)x(\d+)/", src)
                                if m and (int(m.group(1)) < 400 or int(m.group(2)) < 300):
                                    continue
                            if src not in image_urls:
                                image_urls.append(src)

                        if len(image_urls) == prev_count:
                            no_new += 1
                            if no_new >= 3:
                                break
                        else:
                            no_new = 0
                            prev_count = len(image_urls)

                        if gallery:
                            await page.keyboard.press("ArrowRight")
                            await asyncio.sleep(0.8)
                        else:
                            break

                    # Fallback
                    if not image_urls:
                        html = await page.content()
                        soup = BeautifulSoup(html, "html.parser")
                        for img in soup.find_all("img"):
                            src = img.get("src") or img.get("data-src") or img.get("data-original")
                            alt = img.get("alt", "")
                            if not src or not is_valid_property_image(src):
                                continue
                            if alt and "image" not in alt.lower():
                                continue
                            if re.search(r"/\d{2,3}x\d{2,3}/", src):
                                m = re.search(r"/(\d+)x(\d+)/", src)
                                if m and (int(m.group(1)) < 400 or int(m.group(2)) < 300):
                                    continue
                            if src not in image_urls:
                                image_urls.append(src)

                    print(f"    Found {len(image_urls)} images")

                    if image_urls:
                        prop_dir.mkdir(exist_ok=True)
                        prop_dl = 0
                        for img_idx, img_url in enumerate(image_urls, start=1):
                            dest = prop_dir / f"image_{img_idx}.webp"
                            if dest.exists():
                                continue
                            if download_image(img_url, dest):
                                prop_dl += 1
                                total_dl += 1
                            await asyncio.sleep(random.uniform(0.3, 0.6))
                        print(f"    ✓ Saved {prop_dl}/{len(image_urls)} → {prop_dir.name}/")
                        results["success"].append({"num": prop_num, "url": prop_url, "images": prop_dl})
                    else:
                        print(f"    ⚠️  No images")
                        results["failed"].append({"num": prop_num, "url": prop_url, "reason": "No images"})

                except Exception as e:
                    print(f"    ✗ Error: {e}")
                    results["failed"].append({"num": prop_num, "url": prop_url, "reason": str(e)[:100]})

                # ANTI-DETECTION SLEEP
                delay = random.uniform(6, 10)
                print(f"    → Sleeping {delay:.1f}s (anti-detection)")
                await asyncio.sleep(delay)

        except Exception as e:
            print(f"\n  ✗ Batch error: {e}")
        finally:
            await context.close()
            print(f"\n  ✓ Browser closed (Batch {batch_num + 1})")

    return results, total_dl


# ============================================================
# Main
# ============================================================
async def main():
    print("\n" + "=" * 70)
    print("Domain Scraper: Properties 5-20 (Melbourne VIC 3000)")
    print(f"Output:  {OUTPUT_DIR.absolute()}")
    print(f"Profile: {CHROME_PROFILE}")
    print(f"Time:    {datetime.now().strftime('%Y-%m-%d %H:%M:%S')}")
    print("=" * 70)

    if not OUTPUT_DIR.exists():
        print(f"\n❌ Output dir missing: {OUTPUT_DIR}")
        return

    existing = sorted([d.name for d in OUTPUT_DIR.iterdir() if d.is_dir() and d.name.startswith("property_")])
    print(f"\nExisting: {existing}")

    # ---- Phase 1: Collect URLs ----
    urls_file = OUTPUT_DIR / "collected_urls.json"
    if urls_file.exists():
        with open(urls_file) as f:
            all_urls = json.load(f)
        print(f"\n→ Loaded {len(all_urls)} cached URLs")
    else:
        all_urls = await collect_listing_urls(target_count=30)
        if not all_urls:
            print("\n❌ No URLs collected. Exiting.")
            return
        with open(urls_file, "w") as f:
            json.dump(all_urls, f, indent=2)
        print(f"\n✓ Saved {len(all_urls)} URLs")

    # Display URLs
    print(f"\nAll collected URLs ({len(all_urls)}):")
    for i, u in enumerate(all_urls):
        tag = f" → prop_{i+1}" if i >= 4 else " [SKIP]"
        print(f"  [{i+1}]{tag} {u}")

    # Skip first 4
    target_urls = all_urls[4:20]
    if not target_urls:
        print("\n❌ No target URLs (need at least 5 listings). Exiting.")
        return
    print(f"\n✓ Target: {len(target_urls)} URLs (properties 5-{4+len(target_urls)})")

    # ---- Phase 2: Scrape in 4 batches of 4 ----
    all_results = {"success": [], "failed": []}
    grand_total = 0

    for batch_num in range(4):
        bs = batch_num * 4
        be = min(bs + 4, len(target_urls))
        batch_urls = target_urls[bs:be]
        if not batch_urls:
            break

        ws = random.choice(WINDOW_SIZES)
        results, dl = await scrape_batch(batch_urls, 5 + bs, ws, batch_num)

        all_results["success"].extend(results["success"])
        all_results["failed"].extend(results["failed"])
        grand_total += dl

        if batch_num < 3 and be < len(target_urls):
            pause = random.uniform(4, 7)
            print(f"\n→ Inter-batch pause {pause:.1f}s...")
            await asyncio.sleep(pause)

    # ---- Summary ----
    print(f"\n{'=' * 70}")
    print("DONE")
    print("=" * 70)
    print(f"Success: {len(all_results['success'])} properties")
    for s in all_results["success"]:
        print(f"  ✓ property_{s['num']}: {s['images']} images")
    print(f"Failed:  {len(all_results['failed'])} properties")
    for f in all_results["failed"]:
        print(f"  ✗ property_{f['num']}: {f['reason'][:80]}")
    print(f"Total images: {grand_total}")

    with open(OUTPUT_DIR / "scrape_summary_5_20.json", "w") as f:
        json.dump(all_results, f, indent=2)

    all_dirs = sorted([d.name for d in OUTPUT_DIR.iterdir() if d.is_dir() and "property_" in d.name])
    print(f"\nAll property dirs ({len(all_dirs)}):")
    for d in all_dirs:
        n = len(list((OUTPUT_DIR / d).glob("image_*")))
        print(f"  {d}: {n} images")
    print("\nDone.")


if __name__ == "__main__":
    asyncio.run(main())
