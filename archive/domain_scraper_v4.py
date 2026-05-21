#!/usr/bin/env python3
"""
Domain.com.au 房源图片爬虫 v4

使用 Playwright + playwright-stealth 绕过反爬虫保护
"""

import argparse
import random
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin

import requests
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright
from playwright_stealth import Stealth


class DomainScraper:
    """Domain.com.au 房源图片爬虫"""

    BASE_URL = "https://www.domain.com.au"

    def __init__(self, area: str = "sydney-nsw-2000", max_pages: int = None, round_id: str = None):
        self.area = area
        self.max_pages = max_pages
        self.round_id = round_id or datetime.now().strftime("%Y%m%d_%H%M%S")
        self.base_dir = Path("data") / f"round_{self.round_id}"
        self.base_dir.mkdir(parents=True, exist_ok=True)

        self.session = requests.Session()
        self.session.headers.update({
            "User-Agent": "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36"
        })

    def _get_next_property_id(self) -> int:
        """获取下一个房源 ID"""
        existing_dirs = [d for d in self.base_dir.iterdir() if d.is_dir() and d.name.startswith("property_")]
        if not existing_dirs:
            return 1
        max_id = max(int(d.name.split("_")[1]) for d in existing_dirs)
        return max_id + 1

    def _get_next_image_id(self, property_dir: Path) -> int:
        """获取下一个图片 ID"""
        existing_files = list(property_dir.glob("image_*.jpg")) + list(property_dir.glob("image_*.png"))
        if not existing_files:
            return 1
        max_id = max(int(f.stem.split("_")[1]) for f in existing_files)
        return max_id + 1

    def _is_valid_property_image(self, url: str) -> bool:
        """判断是否为有效的房源展示图片"""
        if not url:
            return False

        invalid_patterns = [
            "icon", "logo", "map", "badge", "verified", "star", "rating",
            "thumbnail", "placeholder", "static"
        ]
        url_lower = url.lower()
        for pattern in invalid_patterns:
            if pattern in url_lower:
                return False

        return "domain.com.au" in url or "au.realestate.com.au" in url

    async def _get_listing_page_urls(self, page) -> list[str]:
        """获取列表页所有房源的详情页 URL"""
        urls = []

        # 获取页面所有链接
        all_links = await page.query_selector_all("a[href]")

        for link in all_links:
            try:
                href = await link.get_attribute("href")
                if not href:
                    continue

                # 查找房源详情页链接
                if any(pattern in href for pattern in ["/property-details/", "/rent/", "/property/", "/address/"]):
                    # 确保是相对路径或绝对路径
                    if href.startswith("/"):
                        full_url = urljoin(self.BASE_URL, href)
                    else:
                        full_url = href

                    # 排除非房源页面
                    invalid_patterns = ["/search", "/profile", "/agent", "/about", "/login", "/register"]
                    if not any(p in full_url for p in invalid_patterns):
                        if full_url not in urls and "domain.com.au" in full_url:
                            urls.append(full_url)
            except:
                continue

        return urls

    async def _get_property_images(self, page, url: str) -> list[str]:
        """获取房源详情页的图片 URL"""
        await page.goto(url, wait_until="networkidle", timeout=30000)
        await asyncio.sleep(random.uniform(2, 4))

        await self._close_popups(page)

        image_urls = []

        # 从页面源码解析
        html = await page.content()
        soup = BeautifulSoup(html, "html.parser")

        # 查找所有图片标签
        for img in soup.find_all("img"):
            src = img.get("src") or img.get("data-src") or img.get("data-original")
            if src and self._is_valid_property_image(src):
                if src not in image_urls:
                    image_urls.append(src)

        return image_urls

    async def _close_popups(self, page):
        """关闭广告弹窗"""
        popup_selectors = [
            "[aria-label='Close']",
            ".close-button",
            "[class*='close']",
            "[class*='modal'] button",
            "[class*='overlay'] button",
        ]
        for selector in popup_selectors:
            try:
                elements = await page.query_selector_all(selector)
                for elem in elements[:3]:
                    try:
                        await elem.click()
                        await asyncio.sleep(0.5)
                    except:
                        continue
            except:
                continue

    def _download_image(self, url: str, dest_path: Path) -> bool:
        """下载单张图片"""
        try:
            response = self.session.get(url, timeout=30, stream=True)
            response.raise_for_status()

            content_type = response.headers.get("content-type", "")
            if not content_type.startswith("image/"):
                return False

            dest_path.write_bytes(response.content)
            return True
        except Exception as e:
            print(f"    ✗ 下载失败: {e}")
            return False

    async def _scrape_property(self, page, property_url: str, property_idx: int) -> int:
        """爬取单个房源的图片"""
        print(f"\n[{property_idx}] {property_url}")

        try:
            image_urls = await self._get_property_images(page, property_url)
            print(f"  找到 {len(image_urls)} 张图片")

            if not image_urls:
                return 0

            property_dir = self.base_dir / f"property_{property_idx}"
            property_dir.mkdir(exist_ok=True)

            downloaded = 0
            for img_idx, img_url in enumerate(image_urls, start=self._get_next_image_id(property_dir)):
                ext = ".jpg" if "jpg" in img_url else ".png"
                dest_path = property_dir / f"image_{img_idx}{ext}"

                if dest_path.exists():
                    print(f"    ✓ 跳过已存在: {dest_path.name}")
                    continue

                print(f"    ↓ {img_url[:80]}...")
                if self._download_image(img_url, dest_path):
                    downloaded += 1
                    print(f"    ✓ 保存: {dest_path.name}")
                else:
                    print(f"    ✗ 失败")

                await asyncio.sleep(random.uniform(0.3, 0.8))

            return downloaded
        except Exception as e:
            print(f"  ✗ 爬取失败: {e}")
            return 0

    async def _scrape_listing_page(self, page, page_num: int, start_property_idx: int, first_page: bool = False) -> list[tuple[str, int]]:
        """爬取列表页"""
        url = f"{self.BASE_URL}/rent/{self.area}/?ptype=apartment-unit-flat,block-of-units,new-apartments,pent-house&excludedeposittaken=1"
        if page_num > 1:
            url += f"&page={page_num}"

        print(f"\n=== 爬取列表页 {page_num}: {url} ===")

        # 首次访问先去主页建立会话
        if first_page:
            print("→ 访问主页建立会话...")
            await page.goto(self.BASE_URL, wait_until="networkidle", timeout=30000)
            await asyncio.sleep(random.uniform(2, 3))

        await page.goto(url, wait_until="networkidle", timeout=30000)
        await asyncio.sleep(random.uniform(3, 5))

        await self._close_popups(page)

        # 获取页面标题用于调试
        title = await page.title()
        print(f"页面标题: {title}")

        if "Access Denied" in title or "AccessDenied" in title:
            print("❌ 被反爬虫系统阻止")
            return []

        property_urls = await self._get_listing_page_urls(page)
        print(f"找到 {len(property_urls)} 个房源")

        # 调试：打印前几个 URL
        for i, u in enumerate(property_urls[:5]):
            print(f"  {i+1}. {u}")

        # 为每个房源分配索引
        result = []
        for i, url in enumerate(property_urls, start=start_property_idx):
            result.append((url, i))

        return result

    async def run(self):
        """运行爬虫"""
        import asyncio
        print(f"\n{'='*60}")
        print(f"Domain.com.au 房源图片爬虫")
        print(f"{'='*60}")
        print(f"地区: {self.area}")
        print(f"轮次: round_{self.round_id}")
        print(f"最大页数: {self.max_pages or '全部'}")
        print(f"存储目录: {self.base_dir.absolute()}")
        print(f"{'='*60}\n")

        async with async_playwright() as p:
            browser = await p.chromium.launch(
                headless=True,
                args=[
                    '--disable-blink-features=AutomationControlled',
                    '--disable-dev-shm-usage',
                    '--no-sandbox',
                    '--disable-setuid-sandbox',
                    '--disable-web-security',
                    '--disable-features=IsolateOrigins,site-per-process'
                ]
            )
            context = await browser.new_context(
                user_agent="Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/131.0.0.0 Safari/537.36",
                viewport={"width": 1920, "height": 1080},
                locale="en-AU",
                timezone_id="Australia/Sydney",
                permissions=["geolocation"],
                geolocation={"latitude": -33.8688, "longitude": 151.2093},
                color_scheme="light"
            )
            page = await context.new_page()

            # 应用 stealth 模式
            stealth = Stealth()
            await stealth.apply_stealth_async(page)

            try:
                page_num = 1
                property_idx = 1
                total_downloaded = 0

                while True:
                    if self.max_pages and page_num > self.max_pages:
                        print(f"\n已达到最大页数限制: {self.max_pages}")
                        break

                    properties = await self._scrape_listing_page(page, page_num, property_idx, first_page=(page_num == 1))

                    if not properties:
                        if page_num == 1:
                            print("\n未找到任何房源，可能被反爬虫阻止或地区参数错误")
                        else:
                            print(f"\n第 {page_num} 页无房源，结束爬取")
                        break

                    for prop_url, prop_idx in properties:
                        downloaded = await self._scrape_property(page, prop_url, prop_idx)
                        total_downloaded += downloaded
                        await asyncio.sleep(random.uniform(1, 3))

                    page_num += 1
                    property_idx = max(p[1] for p in properties) + 1
                    await asyncio.sleep(random.uniform(2, 5))

                print(f"\n{'='*60}")
                print(f"爬取完成！")
                print(f"总计下载: {total_downloaded} 张图片")
                print(f"存储目录: {self.base_dir.absolute()}")
                print(f"{'='*60}\n")

            finally:
                await browser.close()


async def main():
    """主函数"""
    parser = argparse.ArgumentParser(description="Domain.com.au 房源图片爬虫")
    parser.add_argument("--area", type=str, default="sydney-nsw-2000", help="搜索地区")
    parser.add_argument("--max-pages", type=int, default=None, help="最大爬取页数")
    parser.add_argument("--round-id", type=str, default=None, help="爬取轮次标识")

    args = parser.parse_args()

    scraper = DomainScraper(area=args.area, max_pages=args.max_pages, round_id=args.round_id)
    await scraper.run()


if __name__ == "__main__":
    import asyncio
    asyncio.run(main())
