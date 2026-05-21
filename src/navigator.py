"""
页面导航与房源链接提取。

职责：主页访问 → 渐进式导航到搜索页 → 筛选 → 提取房源 URL → 分页。
依赖：browser.py（BrowserManager）, config.py（BASE_URL, SKIP_URL_PATTERNS 等）
被依赖：pipeline.py
"""

import asyncio
import random
import re
from urllib.parse import urljoin

from playwright.async_api import Page

from config import BASE_URL, SKIP_URL_PATTERNS, FILTER_PTYPE, FILTER_EXCLUDE_DEPOSIT_TAKEN


class Navigator:
    """页面导航器：封装所有页面跳转和 URL 提取逻辑。"""

    def __init__(self, area: str = "sydney-nsw-2000"):
        self.area = area

    def _build_search_url(self) -> str:
        return f"{BASE_URL}/rent/{self.area}/"

    def _build_filter_url(self) -> str:
        return (
            f"{BASE_URL}/rent/{self.area}/"
            f"?ptype={FILTER_PTYPE}"
            f"&excludedeposittaken={FILTER_EXCLUDE_DEPOSIT_TAKEN}"
        )

    async def goto_homepage(self, page: Page) -> str:
        """访问主页，返回页面标题。"""
        await page.goto(BASE_URL, wait_until="domcontentloaded", timeout=60000)
        await asyncio.sleep(3)
        return await page.title()

    async def navigate_to_search(self, page: Page) -> str:
        """
        从主页渐进式导航到搜索页（点击导航链接，不直接跳转 URL）。
        原因：直接跳转搜索 URL 会触发 Akamai 反爬规则。
        返回当前 URL。
        """
        rent_link = await page.query_selector('a[href*="/rent/"]')
        if rent_link:
            await rent_link.evaluate("el => el.click()")
            await page.wait_for_load_state("domcontentloaded", timeout=60000)
            await asyncio.sleep(3)
        else:
            await page.goto(self._build_search_url(),
                            wait_until="domcontentloaded", timeout=60000)
            await asyncio.sleep(3)

        return page.url

    async def apply_filters(self, page: Page) -> str:
        """
        添加筛选条件（公寓类型 + 排除已租）。
        如果筛选后被阻止，回退到无筛选版本。
        返回页面标题。
        """
        current_url = page.url
        if "?ptype=" in current_url:
            return await page.title()

        filter_url = self._build_filter_url()
        await page.goto(filter_url, wait_until="domcontentloaded", timeout=60000)
        await asyncio.sleep(5)

        title = await page.title()
        if "Access Denied" in title:
            await page.goto(self._build_search_url(),
                            wait_until="domcontentloaded", timeout=60000)
            await asyncio.sleep(5)

        return await page.title()

    async def get_listing_urls(self, page: Page) -> list[str]:
        """
        从当前列表页提取所有房源详情页 URL。

        匹配规则：domain.com.au/...-{5位以上数字ID}
        排除导航、搜索、分页等非房源链接。
        """
        urls: list[str] = []
        links = await page.query_selector_all("a[href]")

        for link in links:
            try:
                href = await link.get_attribute("href")
                if not href:
                    continue

                if any(s in href for s in SKIP_URL_PATTERNS):
                    continue

                full = urljoin(BASE_URL, href)
                if "domain.com.au" in full and re.search(r"-\d{5,}$", href.split("?")[0]):
                    if full not in urls:
                        urls.append(full)
            except Exception:
                continue

        return urls

    async def wait_for_listings(self, page: Page):
        """等待房源列表卡片渲染完成。"""
        try:
            await page.wait_for_selector("a[href*='-nsw-2000-']", timeout=15000)
        except Exception:
            pass

    def build_page_url(self, base: str, page_num: int) -> str:
        """构造分页 URL。"""
        base_clean = base.split("&page=")[0] if "&page=" in base else base.rstrip("/")
        return f"{base_clean}&page={page_num}"
