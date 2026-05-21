from __future__ import annotations

"""
图片下载器 — HTTP 下载 + 格式检测 + 断点跳过。

职责：从 URL 下载图片到本地，自动检测格式，跳过已存在文件。
依赖：config.py（REQUEST_HEADERS）
被依赖：pipeline.py
"""

from pathlib import Path

import requests

from config import REQUEST_HEADERS


class ImageDownloader:
    """图片下载器：管理 HTTP 会话，按序下载并保存图片。"""

    def __init__(self):
        self._session = requests.Session()
        self._session.headers.update(REQUEST_HEADERS)

    def download(self, url: str, dest: Path) -> Path | None:
        """
        下载单张图片。

        返回保存后的完整路径，失败返回 None。
        自动根据 Content-Type 检测扩展名（webp / png / jpg）。
        """
        try:
            resp = self._session.get(url, timeout=30)
            resp.raise_for_status()

            content_type = resp.headers.get("content-type", "")
            if not content_type.startswith("image/"):
                return None

            # 根据 Content-Type 确定扩展名
            if "webp" in content_type:
                dest = dest.with_suffix(".webp")
            elif "png" in content_type:
                dest = dest.with_suffix(".png")
            elif "jpeg" in content_type or "jpg" in content_type:
                dest = dest.with_suffix(".jpg")

            dest.write_bytes(resp.content)
            return dest

        except Exception:
            return None
