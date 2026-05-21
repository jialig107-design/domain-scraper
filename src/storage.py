from __future__ import annotations

"""
文件系统存储管理 — 负责轮次/房源目录的创建与查询。

职责：封装所有数据目录的组织逻辑，提供简洁的路径 API。
依赖：config.py（DATA_DIR, MIN_IMAGE_WIDTH, MIN_IMAGE_HEIGHT）
被依赖：pipeline.py, downloader.py
"""

from datetime import datetime
from pathlib import Path

from config import DATA_DIR


class StorageManager:
    """数据存储管理器：创建和管理 round_N/property_M 目录结构。"""

    def __init__(self, round_id: str | None = None):
        self.round_id = round_id or datetime.now().strftime("%Y%m%d_%H%M%S")
        self.round_dir = DATA_DIR / f"round_{self.round_id}"

    def ensure_round_dir(self) -> Path:
        """创建轮次目录（幂等）。"""
        self.round_dir.mkdir(parents=True, exist_ok=True)
        return self.round_dir

    def ensure_property_dir(self, index: int) -> Path:
        """创建并返回房源子目录（幂等）。"""
        prop_dir = self.round_dir / f"property_{index}"
        prop_dir.mkdir(exist_ok=True)
        return prop_dir

    def get_next_image_id(self, prop_dir: Path) -> int:
        """扫描已有文件，返回下一个图片序号（用于断点续传）。"""
        existing = list(prop_dir.glob("image_*.*"))
        if not existing:
            return 1
        nums = []
        for f in existing:
            try:
                nums.append(int(f.stem.split("_")[1]))
            except (IndexError, ValueError):
                pass
        return max(nums) + 1 if nums else 1
