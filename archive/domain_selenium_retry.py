#!/usr/bin/env python3
"""
Domain.com.au Selenium 重试爬虫 - property_5 ~ property_20
使用 undetected-chromedriver 绕过 Akamai 反爬保护。

反爬策略:
  1. 随机延迟 5~10 秒（每次详情页之间）
  2. 每 4 套房源重启浏览器（绕过会话级限流）
  3. 每批使用不同的窗口尺寸（随机化指纹）
"""

import os
import random
import re
import sys
import time
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
import undetected_chromedriver as uc
from selenium.webdriver.common.by import By
from selenium.webdriver.common.keys import Keys
from selenium.webdriver.support.ui import WebDriverWait
from selenium.webdriver.support import expected_conditions as EC
from selenium.common.exceptions import TimeoutException, NoSuchElementException


# ===== 配置 =====
BASE_DIR = Path("/Users/macbookair/Desktop/Domain/data/round_20260520_094206")
AREA = "sydney-nsw-2000"
BASE_URL = "https://www.domain.com.au"

START_PROPERTY = 5
END_PROPERTY = 20
BATCH_SIZE = 4

# 窗口尺寸池
WINDOW_SIZES = [
    (1366, 768),
    (1440, 900),
    (1920, 1080),
    (1536, 864),
]

# User-Agent 池
USER_AGENTS = [
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
    "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/18.3 Safari/605.1.15",
    "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
]


def is_valid_property_image(url):
    if not url:
        return False
    invalid = ["icon", "logo", "map", "badge", "verified", "star", "rating",
               "placeholder", "static/media", "avatar", "agent", "agency"]
    lower = url.lower()
    if any(kw in lower for kw in invalid):
        return False
    valid_domains = ["domainstatic.com.au", "domain.com.au", "au.realestate.com.au"]
    return any(d in lower for d in valid_domains)


def close_popups_safe(driver):
    """安全尝试关闭弹窗"""
    selectors = [
        "[aria-label='Close']",
        "[data-testid='close']",
        "button[class*='close']",
    ]
    for sel in selectors:
        try:
            for elem in driver.find_elements(By.CSS_SELECTOR, sel):
                try:
                    if elem.is_displayed():
                        elem.click()
                        time.sleep(0.3)
                except Exception:
                    pass
        except Exception:
            pass


def get_listing_urls_safe(driver):
    """从当前页面收集房源详情页 URL"""
    urls = []
    try:
        links = driver.find_elements(By.CSS_SELECTOR, "a[href]")
        for link in links:
            try:
                href = link.get_attribute("href")
                if not href:
                    continue
                skip_patterns = [
                    "/rent/", "/sale/", "/advice/", "/news/", "/property-profile",
                    "/real-estate-", "/group/", "/new-homes", "/auction-",
                    "/research/", "/living/", "/owners", "/rural", "/app/",
                    "/landing/", "/house-and-land", "page=", "?ptype=",
                    "/inspection-times", "displaymap", "topspot"
                ]
                if any(s in href for s in skip_patterns):
                    continue
                full = urljoin(BASE_URL, href)
                if "domain.com.au" in full and re.search(r"-\d{5,}$", href.split("?")[0]):
                    if full not in urls:
                        urls.append(full)
            except Exception:
                continue
    except Exception as e:
        print(f"    ⚠️ 收集 URL 时出错: {e}")
    return urls


def get_property_images_selenium(driver, url):
    """打开房源详情页并提取所有展示图 URL"""
    image_urls = set()

    try:
        print(f"    → 加载详情页...")
        driver.get(url)
        time.sleep(random.uniform(3, 5))

        # 检测是否被阻止
        title = driver.title
        if "Access Denied" in title or "blocked" in title.lower():
            print(f"    ⚠️ 页面被阻止: {title}")
            return []

        close_popups_safe(driver)

        # 尝试点击 Photos 按钮打开相册
        photo_selectors = [
            'button[aria-label="Launch Photos"]',
            'button[aria-label="Photos"]',
            'a[aria-label*="photo" i]',
            'button:has-text("Photos")',
            '[data-testid="photos-button"]',
        ]
        gallery_opened = False
        for sel in photo_selectors:
            try:
                btn = driver.find_element(By.CSS_SELECTOR, sel)
                if btn.is_displayed():
                    btn.click()
                    time.sleep(2)
                    print(f"    ✓ 已打开相册查看器")
                    gallery_opened = True
                    break
            except Exception:
                continue

        if gallery_opened:
            prev_count = 0
            no_new_count = 0
            for _ in range(50):
                html = driver.page_source
                soup = BeautifulSoup(html, "html.parser")
                for img in soup.find_all("img"):
                    src = img.get("src") or img.get("data-src") or img.get("data-original")
                    alt = img.get("alt", "")
                    if not src or not is_valid_property_image(src):
                        continue
                    if alt and "image" not in alt.lower():
                        continue
                    size_match = re.search(r"/(\d+)x(\d+)/", src)
                    if size_match:
                        w, h = int(size_match.group(1)), int(size_match.group(2))
                        if w < 400 or h < 300:
                            continue
                    image_urls.add(src)

                if len(image_urls) == prev_count:
                    no_new_count += 1
                    if no_new_count >= 3:
                        break
                else:
                    no_new_count = 0
                    prev_count = len(image_urls)

                # 键盘右箭头翻页
                from selenium.webdriver.common.action_chains import ActionChains
                actions = ActionChains(driver)
                actions.send_keys(Keys.ARROW_RIGHT).perform()
                time.sleep(0.8)

        # 如果相册没打开，从页面直接提取
        if not image_urls:
            print(f"    → 从页面直接提取图片...")
            html = driver.page_source
            soup = BeautifulSoup(html, "html.parser")
            for img in soup.find_all("img"):
                src = img.get("src") or img.get("data-src") or img.get("data-original")
                alt = img.get("alt", "")
                if not src or not is_valid_property_image(src):
                    continue
                if alt and "image" not in alt.lower():
                    continue
                size_match = re.search(r"/(\d+)x(\d+)/", src)
                if size_match:
                    w, h = int(size_match.group(1)), int(size_match.group(2))
                    if w < 400 or h < 300:
                        continue
                image_urls.add(src)

    except Exception as e:
        print(f"    ✗ 提取图片时出错: {e}")

    return list(image_urls)


def download_image(session, url, dest_path):
    """下载单张图片"""
    try:
        resp = session.get(url, timeout=30)
        resp.raise_for_status()
        content_type = resp.headers.get("content-type", "")
        if not content_type.startswith("image/"):
            return False
        if "webp" in content_type:
            dest_path = dest_path.with_suffix(".webp")
        elif "png" in content_type:
            dest_path = dest_path.with_suffix(".png")
        elif "jpeg" in content_type or "jpg" in content_type:
            dest_path = dest_path.with_suffix(".jpg")
        dest_path.write_bytes(resp.content)
        return True
    except Exception as e:
        print(f"      ✗ 下载失败: {e}")
        return False


def process_batch_selenium(property_urls, start_idx, batch_num, session):
    """处理一批房源（一个浏览器会话）"""
    window_size = WINDOW_SIZES[(batch_num - 1) % len(WINDOW_SIZES)]
    user_agent = USER_AGENTS[(batch_num - 1) % len(USER_AGENTS)]

    print(f"\n{'#'*60}")
    print(f"# 批次 {batch_num}: 窗口 {window_size[0]}x{window_size[1]}")
    print(f"{'#'*60}")

    driver = None
    try:
        options = uc.ChromeOptions()
        options.add_argument(f"--window-size={window_size[0]},{window_size[1]}")
        options.add_argument(f"--user-agent={user_agent}")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--no-first-run")
        options.add_argument("--no-default-browser-check")

        print(f"  → 启动 undetected Chrome...")
        driver = uc.Chrome(options=options, version_main=None)
        driver.set_window_size(window_size[0], window_size[1])
        print(f"  ✓ Chrome 已启动")

        success = 0
        failed = 0
        total_downloaded = 0

        for i, prop_url in enumerate(property_urls):
            actual_idx = start_idx + i
            print(f"\n  {'─'*50}")
            print(f"  [property_{actual_idx}] {prop_url}")

            try:
                images = get_property_images_selenium(driver, prop_url)
                print(f"    找到 {len(images)} 张图片")

                if images:
                    prop_dir = BASE_DIR / f"property_{actual_idx}"
                    prop_dir.mkdir(exist_ok=True)

                    for img_idx, img_url in enumerate(images, start=1):
                        ext = ".jpg"
                        dest = prop_dir / f"image_{img_idx}{ext}"
                        existing = list(prop_dir.glob(f"image_{img_idx}.*"))
                        if dest.exists() or existing:
                            continue
                        if download_image(session, img_url, dest):
                            total_downloaded += 1
                            print(f"      ✓ 保存: {dest.name}")
                        else:
                            print(f"      ✗ 失败: {img_url[:80]}...")
                        time.sleep(random.uniform(0.3, 0.8))

                    success += 1
                    print(f"    ✓ property_{actual_idx} 完成 ({len(images)} 张)")
                else:
                    failed += 1
                    print(f"    ⚠️ property_{actual_idx} 无图片")

            except Exception as e:
                failed += 1
                print(f"    ✗ property_{actual_idx} 异常: {e}")

            # 策略 1: 随机延迟 5~10 秒
            if i < len(property_urls) - 1:
                delay = random.uniform(5, 10)
                print(f"    ⏳ 等待 {delay:.1f} 秒...")
                time.sleep(delay)

    finally:
        if driver:
            print(f"  → 关闭浏览器...")
            driver.quit()

    return success, failed, total_downloaded


def main():
    print(f"\n{'='*60}")
    print(f"Domain Selenium 重试爬虫 - property_{START_PROPERTY} ~ property_{END_PROPERTY}")
    print(f"{'='*60}")
    print(f"输出目录: {BASE_DIR}")
    print(f"延迟: 5~10 秒 / 房源")
    print(f"每批: {BATCH_SIZE} 套")
    print(f"{'='*60}")

    # ---- 步骤 1: 获取房源列表 URL ----
    print(f"\n→ 步骤 1: 获取房源列表...")
    all_urls = []

    driver = None
    try:
        options = uc.ChromeOptions()
        options.add_argument("--window-size=1440,900")
        options.add_argument("--disable-blink-features=AutomationControlled")
        options.add_argument("--no-first-run")

        print("  → 启动 undetected Chrome...")
        driver = uc.Chrome(options=options, version_main=None)
        driver.set_window_size(1440, 900)
        print("  ✓ Chrome 已启动")

        # 先访问主页
        print("  → 访问主页...")
        driver.get(BASE_URL)
        time.sleep(4)
        print(f"    标题: {driver.title[:80]}")

        # 导航到租房列表
        rent_url = f"{BASE_URL}/rent/{AREA}/"
        print(f"  → 导航到: {rent_url}")
        driver.get(rent_url)
        time.sleep(6)

        title = driver.title
        print(f"    标题: {title[:80] if title else '<空>'}")
        print(f"    URL: {driver.current_url}")

        if not title or "Access Denied" in title:
            print("  ⚠️ 被阻止，等待自动恢复...")
            for wait_sec in range(40):
                time.sleep(2)
                try:
                    title = driver.title
                    if title and "Access Denied" not in title and "blocked" not in title.lower():
                        print(f"  ✓ 恢复 (等待 {wait_sec*2}s)")
                        break
                except Exception:
                    pass
            else:
                print(f"  ❌ 持续被阻止，尝试滚动和刷新...")
                driver.execute_script("window.scrollTo(0, 300)")
                time.sleep(2)
                driver.refresh()
                time.sleep(5)
                title = driver.title
                print(f"    刷新后: {title[:80] if title else '<空>'}")

        # 关闭弹窗
        close_popups_safe(driver)

        # 滚动加载更多
        print("  → 滚动加载房源...")
        for i in range(6):
            driver.execute_script(f"window.scrollTo(0, {i * 1000})")
            time.sleep(1.5)

        # 收集 URL
        all_urls = get_listing_urls_safe(driver)
        print(f"\n  ✓ 找到 {len(all_urls)} 个房源")

        if len(all_urls) == 0:
            print("  ⚠️ 未找到房源 URL，输出页面文本诊断...")
            try:
                body_text = driver.find_element(By.TAG_NAME, "body").text
                print(f"  页面内容(前500): {body_text[:500]}")
            except Exception as e:
                print(f"  无法读取: {e}")

            # 尝试打印前30个链接
            try:
                all_links = driver.execute_script("""
                    return Array.from(document.querySelectorAll('a[href]'))
                        .slice(0, 30).map(a => a.href);
                """)
                print(f"  前30个链接:")
                for l in all_links:
                    print(f"    {l}")
            except Exception:
                pass

        for i, u in enumerate(all_urls[:END_PROPERTY]):
            marker = " (跳过)" if i < START_PROPERTY - 1 else ""
            print(f"    [{i+1}]{marker} {u}")

    finally:
        if driver:
            print("  → 关闭列表浏览器...")
            driver.quit()

    # ---- 步骤 2: 计算待处理 URL ----
    if len(all_urls) < START_PROPERTY:
        print(f"\n❌ 房源不足: 只有 {len(all_urls)} 个，需要至少 {START_PROPERTY} 个")
        return

    target_urls = all_urls[START_PROPERTY - 1:END_PROPERTY]
    print(f"\n→ 步骤 2: 待处理房源")
    print(f"  跳过前 {START_PROPERTY - 1} 个")
    print(f"  待处理: {len(target_urls)} 个")

    if not target_urls:
        print("❌ 没有待处理的房源")
        return

    # ---- 步骤 3: 分批处理 ----
    session = requests.Session()
    session.headers.update({
        "User-Agent": USER_AGENTS[0],
        "Accept": "image/webp,image/apng,image/*,*/*;q=0.8",
        "Accept-Language": "en-AU,en;q=0.9",
        "Referer": "https://www.domain.com.au/",
    })

    batches = []
    for i in range(0, len(target_urls), BATCH_SIZE):
        batches.append(target_urls[i:i + BATCH_SIZE])

    print(f"\n→ 步骤 3: 分 {len(batches)} 批处理")
    total_success = 0
    total_failed = 0
    total_images = 0

    for batch_idx, batch_urls in enumerate(batches, start=1):
        start_idx = START_PROPERTY + (batch_idx - 1) * BATCH_SIZE
        s, f, imgs = process_batch_selenium(batch_urls, start_idx, batch_idx, session)
        total_success += s
        total_failed += f
        total_images += imgs

        print(f"\n  批次 {batch_idx} 结果: 成功 {s}, 失败 {f}, 图片 {imgs}")

        if batch_idx < len(batches):
            cooldown = random.uniform(10, 20)
            print(f"  ⏳ 批间冷却 {cooldown:.1f} 秒...")
            time.sleep(cooldown)

    # ---- 汇总 ----
    print(f"\n{'='*60}")
    print(f"重试完成！")
    print(f"成功: {total_success} 套")
    print(f"失败: {total_failed} 套")
    print(f"图片: {total_images} 张")
    print(f"目录: {BASE_DIR}")
    print(f"{'='*60}")

    print(f"\n最终目录:")
    for p_dir in sorted(BASE_DIR.iterdir()):
        if p_dir.is_dir():
            count = len(list(p_dir.glob("image_*.*")))
            print(f"  {p_dir.name}: {count} 张")


if __name__ == "__main__":
    main()
