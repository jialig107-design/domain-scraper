"""
命令行参数解析 — 唯一的对外接口层。

职责：解析 CLI 参数并返回标准化配置字典。
依赖：argparse（标准库）
被依赖：main.py
"""

import argparse


def parse_args() -> argparse.Namespace:
    """解析命令行参数。"""
    parser = argparse.ArgumentParser(
        description="Domain.com.au 房源图片爬虫"
    )
    parser.add_argument(
        "--area",
        default="sydney-nsw-2000",
        help="搜索地区 (格式: suburb-state-postcode)",
    )
    parser.add_argument(
        "--max-pages",
        type=int,
        default=None,
        help="最大爬取页数",
    )
    parser.add_argument(
        "--max-properties",
        type=int,
        default=None,
        help="最大房源数",
    )
    parser.add_argument(
        "--round-id",
        default=None,
        help="轮次标识 (默认时间戳)",
    )
    return parser.parse_args()
