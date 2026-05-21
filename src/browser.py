"""
Chrome 浏览器生命周期管理 — 唯一反爬虫入口。

职责：启动本机 Chrome（持久化 profile），管理页面生命周期，关闭弹窗。
依赖：config.py（CHROME_PATH, USER_DATA_DIR, CHROME_ARGS）
被依赖：navigator.py, gallery.py

这是反爬虫的核心：使用用户本机 Chrome 真实 profile，Akamai 无法区分。
"""

import asyncio
from pathlib import Path

from playwright.async_api import Page, BrowserContext, async_playwright

from config import CHROME_PATH, USER_DATA_DIR, CHROME_ARGS


class BrowserManager:
    """Chrome 浏览器管理器。

    launch_persistent_context 使用本机 Chrome 的持久化用户数据目录，
    携带真实浏览器指纹（cookies, localStorage, 硬件特征），绕过 Akamai 检测。
    """

    def __init__(self):
        self._context: BrowserContext | None = None
        self._playwright = None

    async def start(self) -> Page:
        """启动 Chrome 并返回主页面。

        必须先调用此方法，后续所有页面操作都从返回的 Page 开始。
        """
        USER_DATA_DIR.mkdir(parents=True, exist_ok=True)

        self._playwright = await async_playwright().start()
        self._context = await self._playwright.chromium.launch_persistent_context(
            user_data_dir=str(USER_DATA_DIR.absolute()),
            headless=False,
            executable_path=CHROME_PATH,
            channel="chrome",
            args=CHROME_ARGS,
            no_viewport=True,
        )

        if self._context.pages:
            return self._context.pages[0]
        return await self._context.new_page()

    async def close(self):
        """关闭浏览器，释放资源。"""
        if self._context:
            await self._context.close()

    async def close_popups(self, page: Page):
        """尝试关闭页面上常见的弹窗广告。"""
        selectors = [
            "[aria-label='Close']",
            "[data-testid='close']",
            "button[class*='close']",
            "[class*='modal'] button",
        ]
        for selector in selectors:
            try:
                for elem in await page.query_selector_all(selector):
                    try:
                        if await elem.is_visible():
                            await elem.click()
                            await asyncio.sleep(0.3)
                    except Exception:
                        pass
            except Exception:
                pass

    async def check_access_denied(self, page: Page) -> bool:
        """检查页面是否被 Akamai 阻止。返回 True 表示被阻止。"""
        title = await page.title()
        return "Access Denied" in title
