#!/usr/bin/env python3
"""
Domain.com.au 房源图片爬虫 — 入口。

这是唯一入口点。所有业务逻辑由 src/ 下的模块承载，
cli/args.py 负责参数解析，main.py 只做接线。
"""

import asyncio

from cli.args import parse_args
from src.pipeline import ScrapePipeline


async def main():
    args = parse_args()
    pipeline = ScrapePipeline(
        area=args.area,
        max_pages=args.max_pages,
        max_properties=args.max_properties,
        round_id=args.round_id,
    )
    await pipeline.run()


if __name__ == "__main__":
    asyncio.run(main())
