#!/usr/bin/env python3
"""
Domain.com.au 重试爬虫 - property_5 ~ property_20
针对反爬速率限制的三种策略：
  1. 随机延迟 5~10 秒（每次详情页加载之间）
  2. 每 4 套房源重启浏览器（绕过会话级限流）
  3. 每批使用不同的窗口尺寸（随机化指纹）

图片保存到指定的同一轮次目录，子文件夹命名为 property_5 ~ property_20。
"""

import asyncio
import random
import re
import sys
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright
from playwright_stealth import Stealth


# ===== 配置 =====
BASE_DIR = Path("/Users/macbookair/Desktop/Domain/data/round_20260520_094206")
AREA = "sydney-nsw-2000"
BASE_URL = "https://www.domain.com.au"

START_PROPERTY = 5   # 从 property_5 开始（跳过 property_1~4）
END_PROPERTY = 20    # 到 property_20
BATCH_SIZE = 4       # 每批 4 套，每批后重启浏览器

# 窗口尺寸池（每批随机选择一个）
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

# Chrome 路径
CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"

# 详情页间延迟范围（秒）
DELAY_BETWEEN_PROPERTIES = (5, 10)


def is_valid_property_image(url: str) -> bool:
    if not url:
        return False
    invalid_keywords = [
        "icon", "logo", "map", "badge", "verified", "star", "rating",
        "placeholder", "static/media", "avatar", "agent", "agency"
    ]
    lower = url.lower()
    if any(kw in lower for kw in invalid_keywords):
        return False
    valid_domains = ["domainstatic.com.au", "domain.com.au", "au.realestate.com.au"]
    return any(d in lower for d in valid_domains)


async def close_popups(page):
    """尝试关闭各种弹窗"""
    selectors = [
        "[aria-label='Close']",
        "[data-testid='close']",
        "button[class*='close']",
        "[class*='modal'] button",
    ]
    for selector in selectors:
        try:
            elements = await page.query_selector_all(selector)
            for elem in elements:
                try:
                    if await elem.is_visible():
                        await elem.click()
                        await asyncio.sleep(0.3)
                except Exception:
                    pass
        except Exception:
            pass


async def get_listing_urls(page) -> list:
    """从当前页面收集所有房源详情页 URL"""
    urls = []
    links = await page.query_selector_all("a[href]")
    for link in links:
        try:
            href = await link.get_attribute("href")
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
    return urls


async def get_property_images(page, url: str) -> list:
    """打开房源详情页并提取所有展示图 URL"""
    image_urls = []

    try:
        print(f"    → 正在加载详情页...")
        await page.goto(url, wait_until="domcontentloaded", timeout=60000)
        # 页面加载后等待内容渲染
        await asyncio.sleep(random.uniform(3, 5))

        # 检测是否被阻止
        title = await page.title()
        if "Access Denied" in title or "blocked" in title.lower():
            print(f"    ⚠️ 页面被阻止 (Access Denied)")
            # 给用户一点时间手动处理（但不要太长，整体超时会控制）
            await asyncio.sleep(2)
            title = await page.title()
            if "Access Denied" in title:
                return []

        await close_popups(page)

        # 尝试点击 "Photos" / "Launch Photos" 按钮打开相册查看器
        photo_selectors = [
            'button[aria-label="Launch Photos"]',
            'button[aria-label="Photos"]',
            'a[aria-label*="photo" i]',
            'a[aria-label*="Photo" i]',
            'button:has-text("Photos")',
            '[data-testid="photos-button"]',
            'button:has-text("Gallery")',
        ]
        gallery_opened = False
        for sel in photo_selectors:
            try:
                btn = await page.query_selector(sel)
                if btn and await btn.is_visible():
                    await btn.click()
                    await asyncio.sleep(2)
                    print(f"    ✓ 已打开相册查看器")
                    gallery_opened = True
                    break
            except Exception:
                continue

        if gallery_opened:
            # 在相册中用键盘右箭头翻页收集所有图片
            prev_count = 0
            no_new_count = 0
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
                    # 排除小尺寸缩略图
                    size_match = re.search(r"/(\d+)x(\d+)/", src)
                    if size_match:
                        w, h = int(size_match.group(1)), int(size_match.group(2))
                        if w < 400 or h < 300:
                            continue
                    if src not in image_urls:
                        image_urls.append(src)

                if len(image_urls) == prev_count:
                    no_new_count += 1
                    if no_new_count >= 3:
                        break
                else:
                    no_new_count = 0
                    prev_count = len(image_urls)

                await page.keyboard.press("ArrowRight")
                await asyncio.sleep(0.8)

        # 如果相册没有打开，从页面直接提取
        if not image_urls:
            print(f"    → 相册未打开，从页面直接提取图片...")
            html = await page.content()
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
                if src not in image_urls:
                    image_urls.append(src)

    except Exception as e:
        print(f"    ✗ 提取图片时出错: {e}")

    return image_urls


def download_image(session: requests.Session, url: str, dest_path: Path) -> bool:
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


async def process_batch(property_urls: list, start_idx: int, batch_num: int,
                        session: requests.Session) -> tuple:
    """
    处理一个批次的房源。
    返回 (成功数量, 失败数量, 下载图片总数)
    """
    window_size = WINDOW_SIZES[(batch_num - 1) % len(WINDOW_SIZES)]
    user_agent = USER_AGENTS[(batch_num - 1) % len(USER_AGENTS)]

    print(f"\n{'#'*60}")
    print(f"# 批次 {batch_num}: 窗口 {window_size[0]}x{window_size[1]}, UA 池 #{batch_num % len(USER_AGENTS)}")
    print(f"{'#'*60}")

    # 使用独立 profile 避免污染
    user_data_dir = str(Path("data").absolute() / f"chrome_retry_batch_{batch_num}")

    print(f"  → 启动 Chrome (视口: {window_size[0]}x{window_size[1]})...")
    async with async_playwright() as p:
        context = await p.chromium.launch_persistent_context(
            user_data_dir=user_data_dir,
            headless=False,
            executable_path=CHROME_PATH,
            channel="chrome",
            viewport={"width": window_size[0], "height": window_size[1]},
            args=[
                '--disable-blink-features=AutomationControlled',
                '--disable-features=TranslateUI',
            ],
        )

        page = context.pages[0] if context.pages else await context.new_page()

        # Stealth evasion
        await stealth_async(page)

        success = 0
        failed = 0
        total_downloaded = 0

        try:
            for i, prop_url in enumerate(property_urls):
                actual_idx = start_idx + i
                print(f"\n  {'─'*50}")
                print(f"  [property_{actual_idx}] {prop_url}")

                try:
                    images = await get_property_images(page, prop_url)
                    print(f"    找到 {len(images)} 张图片")

                    if images:
                        prop_dir = BASE_DIR / f"property_{actual_idx}"
                        prop_dir.mkdir(exist_ok=True)

                        for img_idx, img_url in enumerate(images, start=1):
                            ext = ".jpg"
                            dest = prop_dir / f"image_{img_idx}{ext}"
                            # 如果已存在，跳过
                            if dest.exists() or prop_dir.glob(f"image_{img_idx}.*"):
                                continue
                            if download_image(session, img_url, dest):
                                total_downloaded += 1
                                print(f"      ✓ 保存: {dest.name}")
                            else:
                                print(f"      ✗ 失败: {img_url[:80]}...")
                            await asyncio.sleep(random.uniform(0.3, 0.8))

                        success += 1
                        print(f"    ✓ property_{actual_idx} 完成 ({len(images)} 张)")
                    else:
                        failed += 1
                        print(f"    ⚠️ property_{actual_idx} 无图片，记录为失败")

                except Exception as e:
                    failed += 1
                    print(f"    ✗ property_{actual_idx} 异常: {e}")

                # 策略1: 随机延迟 5~10 秒（除非是最后一个）
                if i < len(property_urls) - 1:
                    delay = random.uniform(*DELAY_BETWEEN_PROPERTIES)
                    print(f"    ⏳ 等待 {delay:.1f} 秒后继续...")
                    await asyncio.sleep(delay)

        finally:
            # 策略2: 每批结束后关闭浏览器
            print(f"\n  → 批次 {batch_num} 完成，关闭浏览器...")
            await context.close()

    return success, failed, total_downloaded


async def main():
    print(f"\n{'='*60}")
    print(f"Domain 重试爬虫 - property_{START_PROPERTY} ~ property_{END_PROPERTY}")
    print(f"{'='*60}")
    print(f"输出目录: {BASE_DIR}")
    print(f"延迟范围: {DELAY_BETWEEN_PROPERTIES[0]}~{DELAY_BETWEEN_PROPERTIES[1]} 秒")
    print(f"每批数量: {BATCH_SIZE}")
    print(f"{'='*60}")

    # ---- 步骤 1: 获取房源列表 URL ----
    print(f"\n→ 步骤 1: 获取房源列表...")
    # 尝试多种方式绕过 Akamai

    all_urls = []
    strategies = [
        # 策略 A: 直接访问搜索结果页 (较少保护的路径)
        {"name": "直接搜索URL", "url": f"{BASE_URL}/rent/{AREA}/"},
        # 策略 B: 通过搜索参数
        {"name": "搜索参数URL", "url": f"{BASE_URL}/rent/?suburb={AREA.replace('-nsw-2000', '')}-nsw-2000"},
        # 策略 C: 不带 postcode
        {"name": "无邮编URL", "url": f"{BASE_URL}/rent/sydney-nsw/"},
        # 策略 D: 使用 sale 页面 + 过滤
        {"name": "sale路径", "url": f"{BASE_URL}/sale/{AREA}/"},
    ]

    for strategy in strategies:
        if all_urls:
            break

        print(f"\n  → 尝试策略: {strategy['name']}")
        user_data_dir = str(Path("data").absolute() / f"chrome_retry_{strategy['name'].replace(' ', '_')}")

        async with async_playwright() as p:
            context = await p.chromium.launch_persistent_context(
                user_data_dir=user_data_dir,
                headless=False,
                args=[
                    '--disable-blink-features=AutomationControlled',
                    '--no-first-run',
                    '--no-default-browser-check',
                ],
                no_viewport=True,
            )
            page = context.pages[0] if context.pages else await context.new_page()

            # Stealth - comprehensive evasion
            stealth = Stealth(
                navigator_languages_override=('en-AU', 'en'),
                navigator_platform_override='MacIntel',
                navigator_vendor_override='Google Inc.',
                chrome_runtime=True,
            )
            await stealth.apply_stealth_async(context)

            try:
                # 先访问主页暖身
                print(f"    访问主页暖身...")
                await page.goto(BASE_URL, wait_until="domcontentloaded", timeout=60000)
                await asyncio.sleep(4)
                home_title = await page.title()
                print(f"    主页: {home_title[:80]}")

                if "Access Denied" in home_title:
                    print(f"    主页被阻止，跳过此策略")
                    continue

                # 导航到目标 URL
                print(f"    导航到: {strategy['url']}")
                await page.goto(strategy['url'], wait_until="networkidle", timeout=90000)
                await asyncio.sleep(5)

                target_title = await page.title()
                print(f"    目标页: {target_title[:80]}")
                print(f"    URL: {page.url}")

                if not target_title or "Access Denied" in target_title or "blocked" in target_title.lower():
                    print(f"    被阻止或空白页面")
                    # 尝试滚动触发重新加载
                    await page.evaluate("window.scrollTo(0, 300)")
                    await asyncio.sleep(3)
                    target_title = await page.title()
                    if "Access Denied" in target_title:
                        print(f"    仍然被阻止")
                        continue

                # 收集 URL
                await close_popups(page)
                for i in range(5):
                    await page.evaluate(f"window.scrollTo(0, {i * 1200})")
                    await asyncio.sleep(1.5)

                all_urls = await get_listing_urls(page)
                print(f"    ✓ 找到 {len(all_urls)} 个房源")

            except Exception as e:
                print(f"    异常: {e}")
            finally:
                await context.close()

            if all_urls:
                print(f"\n  ✓ 策略 '{strategy['name']}' 成功!")
                for i, u in enumerate(all_urls[:END_PROPERTY]):
                    marker = " (跳过)" if i < START_PROPERTY - 1 else ""
                    print(f"    [{i+1}]{marker} {u}")
                break

    # ---- 步骤 2: 计算需要处理的 URL ----
    # 跳过前 START_PROPERTY-1 个（即 property_1 ~ property_4）
    # 取 property_5 ~ property_20（共 16 个）
    target_urls = all_urls[START_PROPERTY - 1:END_PROPERTY]
    print(f"\n→ 步骤 2: 待处理房源")
    print(f"  跳过前 {START_PROPERTY - 1} 个 (已爬取)")
    print(f"  待处理: {len(target_urls)} 个 (property_{START_PROPERTY} ~ property_{START_PROPERTY + len(target_urls) - 1})")

    if not target_urls:
        print("❌ 没有待处理的房源，退出")
        return

    # ---- 步骤 3: 分批处理 ----
    session = requests.Session()
    session.headers.update({
        "User-Agent": USER_AGENTS[0],
        "Accept": "image/webp,image/apng,image/*,*/*;q=0.8",
        "Accept-Language": "en-AU,en;q=0.9",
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
        s, f, imgs = await process_batch(batch_urls, start_idx, batch_idx, session)
        total_success += s
        total_failed += f
        total_images += imgs

        print(f"\n  批次 {batch_idx} 结果: 成功 {s}, 失败 {f}, 图片 {imgs}")

        # 批间额外延迟（让系统"冷却"）
        if batch_idx < len(batches):
            cooldown = random.uniform(10, 20)
            print(f"  ⏳ 批间冷却 {cooldown:.1f} 秒...")
            await asyncio.sleep(cooldown)

    # ---- 汇总 ----
    print(f"\n{'='*60}")
    print(f"重试完成！")
    print(f"成功: {total_success} 套")
    print(f"失败: {total_failed} 套")
    print(f"图片: {total_images} 张")
    print(f"目录: {BASE_DIR}")
    print(f"{'='*60}")

    # 列出最终结果
    print(f"\n最终目录内容:")
    for p_dir in sorted(BASE_DIR.iterdir()):
        if p_dir.is_dir():
            count = len(list(p_dir.glob("image_*.*")))
            print(f"  {p_dir.name}: {count} 张")


if __name__ == "__main__":
    asyncio.run(main())
