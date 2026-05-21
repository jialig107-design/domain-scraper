from __future__ import annotations

"""
爬取管道编排器 — 连接所有模块，执行完整的爬取流程。

职责：按顺序编排 浏览器→导航→找房源→相册提取→下载 的完整流程。
依赖：所有 src/ 模块 + config.py
被依赖：main.py

这是唯一了解"全流程"的模块。每个子模块只关心自己的职责。
"""

import asyncio
import random

from config import PAGE_LOAD_DELAY, IMAGE_DOWNLOAD_DELAY, PROPERTY_INTERVAL
from src.browser import BrowserManager
from src.downloader import ImageDownloader
from src.filters import ImageFilter
from src.gallery import GalleryExtractor
from src.navigator import Navigator
from src.storage import StorageManager


class ScrapePipeline:
    """房源图片爬取管道。

    将所有子模块连接成完整的爬取流程。各子模块之间无直接耦合，
    全部通过 Pipeline 协调。

    流程：
      start_browser → visit_homepage → navigate_to_search
      → apply_filters → extract_listing_urls
      → for each property:
          extract_images → download_images
      → paginate and repeat
    """

    def __init__(
        self,
        area: str = "sydney-nsw-2000",
        max_pages: int | None = None,
        max_properties: int | None = None,
        round_id: str | None = None,
    ):
        self.area = area
        self.max_pages = max_pages
        self.max_properties = max_properties

        # 初始化所有子模块
        self._storage = StorageManager(round_id)
        self._browser = BrowserManager()
        self._navigator = Navigator(area)
        self._gallery = GalleryExtractor(ImageFilter())
        self._downloader = ImageDownloader()

        # 运行时计数
        self.properties_scraped = 0
        self.total_downloaded = 0

    # ── 公开 API ──────────────────────────────────────────

    async def run(self):
        """执行完整爬取流程。"""
        self._storage.ensure_round_dir()
        self._print_header()

        try:
            page = await self._browser.start()
            await self._check_and_wait(page, "主页")

            # Phase 1: 导航到搜索列表页
            current_url = await self._navigator.navigate_to_search(page)
            await self._check_and_wait(page, "搜索页")
            await self._navigator.apply_filters(page)
            await self._check_and_wait(page, "筛选页")

            # Phase 2: 提取房源链接
            await self._navigator.wait_for_listings(page)
            await self._browser.close_popups(page)
            urls = await self._navigator.get_listing_urls(page)
            print(f"\n✓ 找到 {len(urls)} 个房源")

            if not urls:
                print("❌ 未找到房源，退出")
                return

            # Phase 3: 逐个爬取
            for idx, url in enumerate(urls, 1):
                if self._limit_reached():
                    break
                await self._scrape_one_property(page, idx, url)

            # Phase 4: 分页
            page_num = 2
            while not self._limit_reached():
                next_url = self._navigator.build_page_url(page.url, page_num)
                print(f"\n{'='*60}")
                print(f"=== 第 {page_num} 页 ===")
                print(f"{'='*60}")

                await page.goto(next_url, wait_until="domcontentloaded", timeout=60000)
                await asyncio.sleep(3)

                if await self._browser.check_access_denied(page):
                    print("❌ 被阻止，停止")
                    break

                page_urls = await self._navigator.get_listing_urls(page)
                if not page_urls:
                    print(f"第 {page_num} 页无房源，结束")
                    break

                for idx_offset, url in enumerate(page_urls):
                    if self._limit_reached():
                        break
                    idx = (page_num - 1) * 20 + idx_offset + 1
                    await self._scrape_one_property(page, idx, url)

                page_num += 1

        finally:
            await self._browser.close()

        self._print_summary()

    # ── 内部方法 ──────────────────────────────────────────

    async def _scrape_one_property(self, page, idx: int, url: str):
        """爬取单个房源的全部图片。"""
        print(f"\n{'─'*50}")
        print(f"[房源 {idx}] {url}")

        try:
            images = await self._gallery.extract(page, url)
            print(f"  找到 {len(images)} 张图片")

            if images:
                prop_dir = self._storage.ensure_property_dir(idx)
                for img_url in images:
                    dest = prop_dir / f"image_{idx}.tmp"  # downloader 会改后缀
                    result = self._downloader.download(img_url, dest)
                    if result:
                        self.total_downloaded += 1
                        print(f"    ✓ 保存: {result.name}")
                    else:
                        print(f"    ✗ 失败: {img_url[:60]}...")
                    await asyncio.sleep(random.uniform(*IMAGE_DOWNLOAD_DELAY))

            self.properties_scraped += 1

        except Exception as e:
            print(f"  ✗ 爬取失败: {e}")

        await asyncio.sleep(random.uniform(*PROPERTY_INTERVAL))

    async def _check_and_wait(self, page, stage: str):
        """检查访问是否被阻止，如需要则等待手动验证。"""
        if await self._browser.check_access_denied(page):
            print(f"❌ {stage} 被阻止")
            print("💡 请在浏览器中手动完成验证后按回车继续...")
            input()
            if await self._browser.check_access_denied(page):
                print(f"❌ {stage} 仍然被阻止，退出")
                raise SystemExit(1)
        print(f"✓ {stage} 访问成功")

    def _limit_reached(self) -> bool:
        if self.max_properties and self.properties_scraped >= self.max_properties:
            print(f"\n✓ 已达最大房源数: {self.max_properties}")
            return True
        return False

    def _print_header(self):
        print(f"\n{'='*60}")
        print("Domain.com.au 房源图片爬虫")
        print(f"{'='*60}")
        print(f"地区: {self.area}")
        print(f"轮次: round_{self._storage.round_id}")
        print(f"最大页数: {self.max_pages or '全部'}")
        print(f"最大房源: {self.max_properties or '全部'}")
        print(f"存储目录: {self._storage.round_dir.absolute()}")
        print(f"{'='*60}\n")

    def _print_summary(self):
        print(f"\n{'='*60}")
        print("爬取完成！")
        print(f"爬取房源: {self.properties_scraped} 套")
        print(f"下载图片: {self.total_downloaded} 张")
        print(f"存储目录: {self._storage.round_dir.absolute()}")
        print(f"{'='*60}\n")
