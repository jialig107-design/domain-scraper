#!/usr/bin/env python3
"""
测试脚本：验证本机 Chrome 能否访问 Domain.com.au
"""

import asyncio
from playwright.async_api import async_playwright


async def test():
    print("启动 Chrome 浏览器...")
    async with async_playwright() as p:
        browser = await p.chromium.launch(headless=False)
        page = await browser.new_page()

        print("访问主页...")
        await page.goto("https://www.domain.com.au/", timeout=60000)

        title = await page.title()
        print(f"页面标题: {title}")

        if "Access Denied" in title:
            print("❌ 被阻止")
        else:
            print("✓ 访问成功")

        print("\n保持浏览器窗口打开 30 秒...")
        print("请手动检查页面状态...")
        await asyncio.sleep(30)

        print("\n访问搜索页面...")
        url = "https://www.domain.com.au/rent/sydney-nsw-2000/?ptype=apartment-unit-flat,block-of-units,new-apartments,pent-house&excludedeposittaken=1"
        await page.goto(url, timeout=60000)

        title = await page.title()
        print(f"搜索页标题: {title}")

        if "Access Denied" in title:
            print("❌ 搜索页被阻止")
        else:
            print("✓ 搜索页访问成功")

            # 尝试获取房源链接
            links = await page.query_selector_all("a[href]")
            print(f"找到 {len(links)} 个链接")

            property_links = []
            for link in links[:10]:
                href = await link.get_attribute("href")
                if href and ("property-details" in href or "/rent/" in href):
                    if "domain.com.au" in href:
                        property_links.append(href)

            print(f"找到 {len(property_links)} 个房源链接")
            for link in property_links[:5]:
                print(f"  - {link}")

        print("\n保持浏览器窗口打开 30 秒...")
        print("如需验证请手动操作...")
        await asyncio.sleep(30)

        await browser.close()
        print("\n测试完成")


if __name__ == "__main__":
    asyncio.run(test())
