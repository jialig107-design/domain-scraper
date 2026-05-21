from __future__ import annotations

"""
图片验证与过滤 — 纯函数集合，无副作用。

职责：判断图片 URL 是否为有效房源展示图。
依赖：config.py（EXCLUDE_PATTERNS, VALID_CDN_DOMAINS, MIN_IMAGE_WIDTH, MIN_IMAGE_HEIGHT）
被依赖：gallery.py

过滤策略（层级顺序）：
  1. CDN 域名白名单 — 只接受已知图片 CDN
  2. URL 模式黑名单 — 排除 icon/logo/map/badge/avatar 等
  3. alt 文本验证 — 展示图 alt 含 "Image"
  4. 尺寸过滤 — 排除 400x300 以下的缩略图
"""

import re

from config import EXCLUDE_PATTERNS, VALID_CDN_DOMAINS, MIN_IMAGE_WIDTH, MIN_IMAGE_HEIGHT


class ImageFilter:
    """房源展示图过滤器。"""

    def is_valid(self, url: str | None) -> bool:
        """一级过滤：URL 是否属于已知图片 CDN 且不包含排除模式。"""
        if not url:
            return False

        lower = url.lower()

        if any(p in lower for p in EXCLUDE_PATTERNS):
            return False

        return any(d in lower for d in VALID_CDN_DOMAINS)

    def is_display_image(self, alt: str | None) -> bool:
        """二级过滤：alt 文本是否标记为展示图（含 'Image'）。"""
        if not alt:
            return False
        return "image" in alt.lower()

    def is_valid_size(self, url: str) -> bool:
        """三级过滤：URL 中嵌入的尺寸参数是否 >= 最小阈值。"""
        match = re.search(r"/(\d{2,3})x(\d{2,3})/", url)
        if not match:
            return True  # 无尺寸信息默认放行
        w, h = int(match.group(1)), int(match.group(2))
        if w < MIN_IMAGE_WIDTH or h < MIN_IMAGE_HEIGHT:
            return False
        return True
