#!/usr/bin/env python3
"""
Domain.com.au 房源图片爬虫

用途：爬取指定地区的租房公寓房源展示图片
特点：自动处理广告弹窗、反爬虫保护、按轮次/房源组织存储
"""

import argparse
import asyncio
import json
import os
import random
import re
import time
from datetime import datetime
from pathlib import Path
from urllib.parse import urljoin, urlparse

import requests
from bs4 import BeautifulSoup
from playwright.async_api import async_playwright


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

    def _is_valid_property_image(self, url: str, alt: str = "") -> bool:
        """判断是否为有效的房源展示图片"""
        # 排除图标、地图、评价等无效图片
        invalid_patterns = [
            r"/icon",
            r"/icon-",
            r"/logo",
            r"/map",
            r"/static/",
            r"logo",
            r"icon",
            r"map",
            r"badge",
            r"verified",
            r"star",
            r"rating"
        ]

        for pattern in invalid_patterns:
            if pattern in url.lower():
                return False

        # 检查 alt 文本
        if alt:
            alt_lower = alt.lower()
            if any(x in alt_lower for x in ["map", "icon", "logo", "rating", "star", "verified", "badge"]):
                return False

        # 检查是否为房源图片（通常在特定路径下）
        # Domain.com.au 的房源图片通常在特定目录下
        valid_domains = [
            "images.domain.com.au",
            "cdn.domain.com.au",
            "i2.au.realestate.com.au",
            "images.squarespace-cdn.com"
        ]

        for domain in valid_domains:
            if domain in url:
                return True

        # 检查 URL 模式（排除小尺寸缩略图）
        if "thumbnail" in url.lower() or "thumb" in url.lower():
            return False

        return False  # 默认不包含

    def _is_domain_image(self, url: str) -> bool:
        """判断是否为 Domain 官方图片"""
        parsed = urlparse(url)
        return parsed.netloc.endswith("domain.com.au") or parsed.netloc.endswith("au.realestate.com.au")

    async def _close_popups(self, page):
        """关闭广告弹窗"""
        # 常见弹窗选择器
        popup_selectors = [
            "[data-testid='close-button']",
            "[aria-label='Close']",
            ".modal-close",
            ".popup-close",
            ".close-button",
            ".overlay-close",
            "[class*='close']",
            "[class*='Close']",
        ]

        for selector in popup_selectors:
            try:
                element = await page.query_selector(selector)
                if element:
                    await element.click()
                    print(f"  → 关闭弹窗: {selector}")
                    await asyncio.sleep(0.5)
            except:
                continue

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
                # Domain.com.au 房源详情页 URL 通常包含这些模式
                if any(pattern in href for pattern in ["/property-details/", "/rent/", "/property/"]):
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
        await asyncio.sleep(random.uniform(1, 2))

        await self._close_popups(page)

        image_urls = []

        # 方法1: 从 HTML 中解析
        html = await page.content()
        soup = BeautifulSoup(html, "html.parser")

        # 查找所有图片标签
        for img in soup.find_all("img"):
            src = img.get("src") or img.get("data-src") or img.get("data-original")
            alt = img.get("alt", "")

            if src:
                # 跳过占位图
                if "placeholder" in src.lower() or src.startswith("data:"):
                    continue

                # 过滤无效图片
                if self._is_domain_image(src) and not any(
                    x in src.lower() for x in ["icon", "logo", "map", "badge", "verified"]
                ):
                    # 去重
                    if src not in image_urls:
                        image_urls.append(src)

        # 方法2: 尝试从 JSON-LD 结构化数据中获取
        scripts = soup.find_all("script", type="application/ld+json")
        for script in scripts:
            try:
                data = json.loads(script.string)
                if isinstance(data, list):
                    for item in data:
                        if isinstance(item, dict):
                            if "image" in item:
                                images = item["image"]
                                if isinstance(images, list):
                                    for img in images:
                                        if img and isinstance(img, str) and img not in image_urls:
                                            image_urls.append(img)
                                elif isinstance(images, str) and images not in image_urls:
                                    image_urls.append(images)
            except:
                continue

        return image_urls

    def _download_image(self, url: str, dest_path: Path) -> bool:
        """下载单张图片"""
        try:
            response = self.session.get(url, timeout=30, stream=True)
            response.raise_for_status()

            # 检查是否为图片
            content_type = response.headers.get("content-type", "")
            if not content_type.startswith("image/"):
                return False

            # 保存图片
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

            # 创建房源目录
            property_dir = self.base_dir / f"property_{property_idx}"
            property_dir.mkdir(exist_ok=True)

            # 下载图片
            downloaded = 0
            for img_idx, img_url in enumerate(image_urls, start=self._get_next_image_id(property_dir)):
                ext = ".jpg" if "jpg" in img_url or "jpeg" in img_url else ".png"
                dest_path = property_dir / f"image_{img_idx}{ext}"

                if dest_path.exists():
                    print(f"    ✓ 跳过已存在: {dest_path.name}")
                    continue

                print(f"    ↓ {img_url}")
                if self._download_image(img_url, dest_path):
                    downloaded += 1
                    print(f"    ✓ 保存: {dest_path.name}")
                else:
                    print(f"    ✗ 失败: {img_url}")

                # 延迟避免被封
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
            await page.goto(self.BASE_URL, wait_until="domcontentloaded", timeout=30000)
            await asyncio.sleep(random.uniform(2, 3))

        await page.goto(url, wait_until="domcontentloaded", timeout=30000)
        await asyncio.sleep(random.uniform(3, 5))

        await self._close_popups(page)

        # 等待房源卡片加载
        try:
            await page.wait_for_selector("a[href*='property-details']", timeout=10000)
        except:
            pass

        # 获取页面标题用于调试
        title = await page.title()
        print(f"页面标题: {title}")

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

            # 添加更全面的初始化脚本来隐藏自动化特征
            await page.add_init_script("""
                // 隐藏 webdriver 属性
                Object.defineProperty(navigator, 'webdriver', {
                    get: () => undefined
                });

                // 伪装 plugins
                Object.defineProperty(navigator, 'plugins', {
                    get: () => [1, 2, 3, 4, 5].map(() => ({
                        name: 'Chrome PDF Plugin',
                        description: 'Portable Document Format',
                        filename: 'internal-pdf-viewer'
                    }))
                });

                // 伪装 languages
                Object.defineProperty(navigator, 'languages', {
                    get: () => ['en-AU', 'en', 'en-US']
                });

                // 伪装 chrome 对象
                window.chrome = {
                    runtime: {},
                    loadTimes: function() {},
                    csi: function() {},
                    app: {}
                };

                // 伪装 permissions
                const originalQuery = window.navigator.permissions.query;
                window.navigator.permissions.query = (parameters) => (
                    parameters.name === 'notifications' ?
                        Promise.resolve({ state: Notification.permission }) :
                        originalQuery(parameters)
                );

                // 伪装 WebGL
                const getParameter = WebGLRenderingContext.prototype.getParameter;
                WebGLRenderingContext.prototype.getParameter = function(parameter) {
                    if (parameter === 37445) {
                        return 'Intel Inc.';
                    }
                    if (parameter === 37446) {
                        return 'Intel Iris OpenGL Engine';
                    }
                    return getParameter.call(this, parameter);
                };
            """)

            try:
                page_num = 1
                property_idx = 1
                total_downloaded = 0

                while True:
                    if self.max_pages and page_num > self.max_pages:
                        print(f"\n已达到最大页数限制: {self.max_pages}")
                        break

                    # 爬取列表页
                    properties = await self._scrape_listing_page(page, page_num, property_idx, first_page=(page_num == 1))

                    if not properties:
                        if page_num == 1:
                            print("\n未找到任何房源，请检查地区参数是否正确")
                        else:
                            print(f"\n第 {page_num} 页无房源，结束爬取")
                        break

                    # 爬取每个房源
                    for prop_url, prop_idx in properties:
                        downloaded = await self._scrape_property(page, prop_url, prop_idx)
                        total_downloaded += downloaded

                        # 延迟
                        await asyncio.sleep(random.uniform(1, 3))

                    page_num += 1
                    property_idx = max(p[1] for p in properties) + 1

                    # 延迟避免被封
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
    parser.add_argument(
        "--area",
        type=str,
        default="sydney-nsw-2000",
        help="搜索地区（如: sydney-nsw-2000, melbourne-vic-3000）"
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=None,
        help="最大爬取页数（默认全部）"
    )
    parser.add_argument(
        "--round-id",
        type=str,
        default=None,
        help="爬取轮次标识（默认使用时间戳）"
    )

    args = parser.parse_args()

    scraper = DomainScraper(area=args.area, max_pages=args.max_pages, round_id=args.round_id)
    await scraper.run()


if __name__ == "__main__":
    asyncio.run(main())
