#!/usr/bin/env python3
"""
Domain.com.au 房源图片爬虫 - 使用本机 Chrome 浏览器

使用 Playwright 连接本机 Chrome，复用用户真实配置文件
"""

import argparse
import asyncio
import random
import re
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright


class DomainScraper:
    BASE_URL = "https://www.domain.com.au"

    def __init__(self, area="sydney-nsw-2000", max_pages=None, max_properties=None, round_id=None):
        self.area = area
        self.max_pages = max_pages
        self.max_properties = max_properties
        self.round_id = round_id or datetime.now().strftime("%Y%m%d_%H%M%S")
        self.base_dir = Path("data") / f"round_{self.round_id}"
        self.base_dir.mkdir(parents=True, exist_ok=True)

        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        })

    def _get_next_image_id(self, property_dir):
        existing = list(property_dir.glob("image_*.*"))
        if not existing:
            return 1
        return max(int(f.stem.split("_")[1]) for f in existing) + 1

    def _is_valid_property_image(self, url):
        if not url:
            return False
        # 排除无效图片
        invalid = ["icon", "logo", "map", "badge", "verified", "star", "rating",
                    "placeholder", "static/media", "avatar", "agent", "agency"]
        lower = url.lower()
        if any(p in lower for p in invalid):
            return False
        # Domain 图片 CDN 域名
        valid = ["domainstatic.com.au", "domain.com.au", "au.realestate.com.au"]
        return any(d in lower for d in valid)

    async def _close_popups(self, page):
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

    async def _get_listing_urls(self, page):
        urls = []
        links = await page.query_selector_all("a[href]")
        for link in links:
            try:
                href = await link.get_attribute("href")
                if not href:
                    continue
                # Domain 房源链接格式: /{address}-{suburb}-{postcode}-{id}
                # 例如: /1-hosking-place-sydney-nsw-2000-18115993
                # 排除导航、搜索、分页等非房源链接
                skip = ["/rent/", "/sale/", "/advice/", "/news/", "/property-profile",
                        "/real-estate-", "/group/", "/new-homes", "/auction-",
                        "/research/", "/living/", "/owners", "/rural", "/app/",
                        "/landing/", "/house-and-land", "page=", "?ptype=",
                        "/inspection-times", "displaymap", "topspot"]
                if any(s in href for s in skip):
                    continue

                full = urljoin(self.BASE_URL, href)
                # 房源链接特征: domain.com.au/xxx-nsw-xxxx-{数字id}
                if "domain.com.au" in full and re.search(r"-\d{5,}$", href.split("?")[0]):
                    if full not in urls:
                        urls.append(full)
            except:
                continue
        return urls

    async def _get_property_images(self, page, url):
        await page.goto(url, wait_until="domcontentloaded", timeout=60000)
        await asyncio.sleep(random.uniform(3, 4))
        await self._close_popups(page)

        image_urls = []

        # 先尝试点击 "Photos" 按钮打开相册查看器
        try:
            photos_btn = await page.query_selector('button[aria-label="Launch Photos"]')
            if photos_btn:
                await photos_btn.click()
                await asyncio.sleep(2)
                print("  → 已打开相册查看器")
        except:
            pass

        # 在相册中用键盘右箭头翻页，收集所有图片
        prev_count = 0
        no_new_count = 0

        for attempt in range(50):  # 最多尝试 50 次
            # 收集当前可见的图片
            html = await page.content()
            soup = BeautifulSoup(html, "html.parser")

            for img in soup.find_all("img"):
                src = img.get("src") or img.get("data-src") or img.get("data-original")
                alt = img.get("alt", "")

                if not src or not self._is_valid_property_image(src):
                    continue

                # 只保留房源展示图（alt 包含 "Image"）
                if alt and "image" not in alt.lower():
                    continue

                # 排除小尺寸缩略图
                if re.search(r"/\d{2,3}x\d{2,3}/", src):
                    size_match = re.search(r"/(\d+)x(\d+)/", src)
                    if size_match:
                        w, h = int(size_match.group(1)), int(size_match.group(2))
                        if w < 400 or h < 300:
                            continue

                if src not in image_urls:
                    image_urls.append(src)

            # 如果连续 3 次没有新图片，认为已翻完
            if len(image_urls) == prev_count:
                no_new_count += 1
                if no_new_count >= 3:
                    break
            else:
                no_new_count = 0
                prev_count = len(image_urls)

            # 用键盘右箭头翻页
            await page.keyboard.press("ArrowRight")
            await asyncio.sleep(0.8)

        # 如果相册没打开，从页面直接提取
        if not image_urls:
            html = await page.content()
            soup = BeautifulSoup(html, "html.parser")
            for img in soup.find_all("img"):
                src = img.get("src") or img.get("data-src") or img.get("data-original")
                alt = img.get("alt", "")
                if not src or not self._is_valid_property_image(src):
                    continue
                if alt and "image" not in alt.lower():
                    continue
                if re.search(r"/\d{2,3}x\d{2,3}/", src):
                    size_match = re.search(r"/(\d+)x(\d+)/", src)
                    if size_match:
                        w, h = int(size_match.group(1)), int(size_match.group(2))
                        if w < 400 or h < 300:
                            continue
                if src not in image_urls:
                    image_urls.append(src)

        return image_urls

    def _download_image(self, url, dest_path):
        try:
            # 直接使用原始 URL 下载（CDN 支持 webp）
            resp = self.session.get(url, timeout=30)
            resp.raise_for_status()
            content_type = resp.headers.get("content-type", "")
            if not content_type.startswith("image/"):
                return False
            # 根据内容类型确定扩展名
            if "webp" in content_type:
                dest_path = dest_path.with_suffix(".webp")
            elif "png" in content_type:
                dest_path = dest_path.with_suffix(".png")
            dest_path.write_bytes(resp.content)
            return True
        except Exception as e:
            print(f"    ✗ 下载失败: {e}")
            return False

    async def run(self):
        print(f"\n{'='*60}")
        print(f"Domain.com.au 房源图片爬虫")
        print(f"{'='*60}")
        print(f"地区: {self.area}")
        print(f"轮次: round_{self.round_id}")
        print(f"最大页数: {self.max_pages or '全部'}")
        print(f"最大房源: {self.max_properties or '全部'}")
        print(f"存储目录: {self.base_dir.absolute()}")
        print(f"{'='*60}\n")

        async with async_playwright() as p:
            # 使用本机 Chrome，独立数据目录避免冲突
            chrome_path = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
            user_data_dir = str(Path("data").absolute() / "chrome_profile")
            Path(user_data_dir).mkdir(parents=True, exist_ok=True)

            print("→ 启动本机 Chrome 浏览器...")
            context = await p.chromium.launch_persistent_context(
                user_data_dir=user_data_dir,
                headless=False,
                executable_path=chrome_path,
                channel="chrome",
                args=[
                    '--start-maximized',
                    '--disable-blink-features=AutomationControlled',
                ],
                no_viewport=True,
            )

            page = context.pages[0] if context.pages else await context.new_page()

            try:
                # Step 1: 访问主页
                print("\n→ 访问主页...")
                await page.goto(self.BASE_URL, wait_until="domcontentloaded", timeout=60000)
                await asyncio.sleep(3)

                title = await page.title()
                print(f"  页面标题: {title}")

                if "Access Denied" in title:
                    print("❌ 主页被阻止")
                    print("💡 请在浏览器中手动完成验证后按回车继续...")
                    input()
                    title = await page.title()
                    if "Access Denied" in title:
                        print("❌ 仍然被阻止，退出")
                        return

                print("✓ 主页访问成功")

                # Step 2: 点击 Rent 链接
                area_simple = self.area.rsplit('-', 2)[0]  # e.g., "melbourne"
                state_part = self.area.split('-')[-2]
                print(f"\n→ 导航到 {area_simple.title()} 租房页面...")
                rent_link = await page.query_selector(f'a[href*="/rent/{area_simple}-{state_part}"]')
                if rent_link:
                    href = await rent_link.get_attribute("href")
                    print(f"  找到链接: {href}")
                    await rent_link.evaluate("el => el.click()")
                    # 等待页面加载完成
                    await page.wait_for_load_state("domcontentloaded", timeout=60000)
                    await asyncio.sleep(3)
                else:
                    print("  未找到链接，直接导航...")
                    await page.goto(f"{self.BASE_URL}/rent/{self.area}/", wait_until="domcontentloaded", timeout=60000)
                    await asyncio.sleep(3)

                title = await page.title()
                current_url = page.url
                print(f"  页面标题: {title}")
                print(f"  当前 URL: {current_url}")

                if "Access Denied" in title:
                    print("❌ 租房页被阻止")
                    print("💡 请在浏览器中手动完成验证后按回车继续...")
                    input()
                    title = await page.title()
                    if "Access Denied" in title:
                        print("❌ 仍然被阻止，退出")
                        return

                # Step 3: 添加筛选条件
                if "?ptype=" not in current_url:
                    print(f"\n→ 添加筛选条件（公寓 + 排除已租）...")
                    filter_url = f"{self.BASE_URL}/rent/{self.area}/?ptype=apartment-unit-flat,block-of-units,new-apartments,pent-house&excludedeposittaken=1"
                    await page.goto(filter_url, wait_until="domcontentloaded", timeout=60000)
                    # 等待筛选结果加载
                    await asyncio.sleep(5)
                    title = await page.title()
                    print(f"  筛选后标题: {title}")

                    if "Access Denied" in title:
                        print("⚠️ 筛选页被阻止，使用无筛选版本继续")
                        await page.goto(f"{self.BASE_URL}/rent/{self.area}/", wait_until="domcontentloaded", timeout=60000)
                        await asyncio.sleep(5)

                # 等待房源列表加载
                print("\n→ 等待房源列表加载...")
                try:
                    # 等待包含房源链接的元素出现（从 area 提取 postcode）
                    area_part = self.area.split('-')[-1]
                    state = self.area.split('-')[-2]
                    await page.wait_for_selector(f"a[href*='-{state}-{area_part}-']", timeout=15000)
                    print("  ✓ 房源列表已加载")
                except:
                    print("  ⚠️ 未检测到房源卡片，继续尝试...")

                await self._close_popups(page)

                # Step 4: 获取房源列表
                property_urls = await self._get_listing_urls(page)
                print(f"\n✓ 找到 {len(property_urls)} 个房源")

                if not property_urls:
                    print("❌ 未找到房源，退出")
                    return

                for i, u in enumerate(property_urls[:5]):
                    print(f"  {i+1}. {u}")

                # Step 5: 爬取房源图片
                properties_scraped = 0
                total_downloaded = 0

                for idx, prop_url in enumerate(property_urls, start=1):
                    if self.max_properties and properties_scraped >= self.max_properties:
                        print(f"\n✓ 已达最大房源数: {self.max_properties}")
                        break

                    print(f"\n{'─'*50}")
                    print(f"[房源 {idx}] {prop_url}")

                    try:
                        images = await self._get_property_images(page, prop_url)
                        print(f"  找到 {len(images)} 张图片")

                        if images:
                            prop_dir = self.base_dir / f"property_{idx}"
                            prop_dir.mkdir(exist_ok=True)

                            for img_idx, img_url in enumerate(images, start=1):
                                ext = ".jpg" if "jpg" in img_url else ".png"
                                dest = prop_dir / f"image_{img_idx}{ext}"
                                if dest.exists():
                                    print(f"    ✓ 跳过: {dest.name}")
                                    continue
                                if self._download_image(img_url, dest):
                                    total_downloaded += 1
                                    print(f"    ✓ 保存: {dest.name}")
                                else:
                                    print(f"    ✗ 失败: {img_url[:60]}...")
                                await asyncio.sleep(random.uniform(0.3, 0.8))

                        properties_scraped += 1

                    except Exception as e:
                        print(f"  ✗ 爬取失败: {e}")

                    await asyncio.sleep(random.uniform(1, 2))

                # Step 6: 分页
                page_num = 2
                while (not self.max_pages or page_num <= self.max_pages) and \
                      (not self.max_properties or properties_scraped < self.max_properties):

                    current_url = page.url
                    base_url = current_url.split("&page=")[0] if "&page=" in current_url else current_url.rstrip("/")
                    next_url = f"{base_url}&page={page_num}"

                    print(f"\n{'='*60}")
                    print(f"=== 第 {page_num} 页 ===")
                    print(f"{'='*60}")

                    await page.goto(next_url, wait_until="domcontentloaded", timeout=60000)
                    await asyncio.sleep(3)

                    title = await page.title()
                    if "Access Denied" in title:
                        print("❌ 被阻止，停止")
                        break

                    page_urls = await self._get_listing_urls(page)
                    if not page_urls:
                        print(f"第 {page_num} 页无房源，结束")
                        break

                    print(f"找到 {len(page_urls)} 个房源")

                    for idx_offset, prop_url in enumerate(page_urls):
                        if self.max_properties and properties_scraped >= self.max_properties:
                            break

                        idx = (page_num - 1) * 20 + idx_offset + 1
                        print(f"\n[房源 {idx}] {prop_url}")

                        try:
                            images = await self._get_property_images(page, prop_url)
                            print(f"  找到 {len(images)} 张图片")

                            if images:
                                prop_dir = self.base_dir / f"property_{idx}"
                                prop_dir.mkdir(exist_ok=True)

                                for img_idx, img_url in enumerate(images, start=1):
                                    ext = ".jpg" if "jpg" in img_url else ".png"
                                    dest = prop_dir / f"image_{img_idx}{ext}"
                                    if dest.exists():
                                        print(f"    ✓ 跳过: {dest.name}")
                                        continue
                                    if self._download_image(img_url, dest):
                                        total_downloaded += 1
                                        print(f"    ✓ 保存: {dest.name}")
                                    else:
                                        print(f"    ✗ 失败: {img_url[:60]}...")
                                    await asyncio.sleep(random.uniform(0.3, 0.8))

                            properties_scraped += 1

                        except Exception as e:
                            print(f"  ✗ 爬取失败: {e}")

                        await asyncio.sleep(random.uniform(1, 2))

                    page_num += 1

                print(f"\n{'='*60}")
                print(f"爬取完成！")
                print(f"爬取房源: {properties_scraped} 套")
                print(f"下载图片: {total_downloaded} 张")
                print(f"存储目录: {self.base_dir.absolute()}")
                print(f"{'='*60}\n")

            except KeyboardInterrupt:
                print(f"\n⚠️ 中断，已保存: {self.base_dir.absolute()}")
            finally:
                await context.close()


async def main():
    parser = argparse.ArgumentParser(description="Domain.com.au 房源图片爬虫")
    parser.add_argument("--area", default="sydney-nsw-2000", help="搜索地区")
    parser.add_argument("--max-pages", type=int, default=None, help="最大爬取页数")
    parser.add_argument("--max-properties", type=int, default=None, help="最大房源数")
    parser.add_argument("--round-id", default=None, help="轮次标识")
    args = parser.parse_args()

    scraper = DomainScraper(
        area=args.area, max_pages=args.max_pages,
        max_properties=args.max_properties, round_id=args.round_id
    )
    await scraper.run()


if __name__ == "__main__":
    asyncio.run(main())
