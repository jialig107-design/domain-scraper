"""
相册导航与图片 URL 提取。

职责：打开房源详情页相册 → 键盘翻页 → 逐张收集图片 URL → 回退页面提取。
依赖：browser.py（BrowserManager）, filters.py（ImageFilter）, config.py（GALLERY_*）
被依赖：pipeline.py
"""

import asyncio
import random

from bs4 import BeautifulSoup
from playwright.async_api import Page

from config import GALLERY_MAX_ATTEMPTS, GALLERY_NO_NEW_LIMIT, GALLERY_FLIP_DELAY, PAGE_LOAD_DELAY
from src.filters import ImageFilter


class GalleryExtractor:
    """相册图片提取器。

    策略：
    1. 点击 "Launch Photos" 打开全屏相册
    2. 键盘 ArrowRight 逐张翻页
    3. 每次翻页后从 DOM 收集新图片
    4. 连续 N 次无新图则退出
    5. 相册未打开时回退到页面静态提取
    """

    def __init__(self, filter_: ImageFilter | None = None):
        self._filter = filter_ or ImageFilter()

    async def extract(self, page: Page, property_url: str) -> list[str]:
        """提取一个房源的全部展示图 URL。"""
        await page.goto(property_url, wait_until="domcontentloaded", timeout=60000)
        await asyncio.sleep(random.uniform(*PAGE_LOAD_DELAY))

        # 尝试打开相册
        try:
            btn = await page.query_selector('button[aria-label="Launch Photos"]')
            if btn:
                await btn.click()
                await asyncio.sleep(2)
        except Exception:
            pass

        # 从相册翻页收集
        urls = await self._collect_from_gallery(page)

        # 回退：相册没打开时直接从页面提取
        if not urls:
            urls = await self._collect_from_page(page)

        return urls

    async def _collect_from_gallery(self, page: Page) -> list[str]:
        """在相册模式中翻页收集图片。"""
        urls: list[str] = []
        no_new_count = 0
        prev_count = 0

        for _ in range(GALLERY_MAX_ATTEMPTS):
            await self._scrape_current_frame(page, urls)

            if len(urls) == prev_count:
                no_new_count += 1
                if no_new_count >= GALLERY_NO_NEW_LIMIT:
                    break
            else:
                no_new_count = 0
                prev_count = len(urls)

            await page.keyboard.press("ArrowRight")
            await asyncio.sleep(GALLERY_FLIP_DELAY)

        return urls

    async def _collect_from_page(self, page: Page) -> list[str]:
        """从详情页 DOM 静态提取（相册未打开的回退方案）。"""
        urls: list[str] = []
        await self._scrape_current_frame(page, urls)
        return urls

    async def _scrape_current_frame(self, page: Page, urls: list[str]):
        """解析当前 DOM 中的所有 <img>，过滤后追加到 urls。"""
        html = await page.content()
        soup = BeautifulSoup(html, "html.parser")

        for img in soup.find_all("img"):
            src = img.get("src") or img.get("data-src") or img.get("data-original")
            alt = img.get("alt", "")

            if not self._filter.is_valid(src):
                continue
            if not self._filter.is_display_image(alt):
                continue
            if not self._filter.is_valid_size(src):
                continue

            if src not in urls:
                urls.append(src)
