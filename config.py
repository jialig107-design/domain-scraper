"""
全局配置常量 — 所有模块共享的配置入口。

职责：集中管理 URL、路径、延时、过滤规则，消除分散的硬编码。
依赖：无（纯数据模块，被所有上层模块依赖）
"""

from pathlib import Path

# ── 目标网站 ──────────────────────────────────────────────
BASE_URL = "https://www.domain.com.au"

# ── 浏览器 ────────────────────────────────────────────────
CHROME_PATH = "/Applications/Google Chrome.app/Contents/MacOS/Google Chrome"
USER_DATA_DIR = Path("data") / "chrome_profile"
CHROME_ARGS = [
    "--start-maximized",
    "--disable-blink-features=AutomationControlled",
]

# ── 请求 ──────────────────────────────────────────────────
REQUEST_HEADERS = {
    "User-Agent": (
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) "
        "AppleWebKit/537.36 (KHTML, like Gecko) "
        "Chrome/131.0.0.0 Safari/537.36"
    )
}

# ── 延时（秒）─────────────────────────────────────────────
PAGE_LOAD_DELAY = (3.0, 4.0)       # 页面加载后等待
IMAGE_DOWNLOAD_DELAY = (0.3, 0.8)  # 图片下载间隔
PROPERTY_INTERVAL = (1.0, 2.0)     # 房源之间间隔
GALLERY_FLIP_DELAY = 0.8           # 相册翻页间隔

# ── 相册 ──────────────────────────────────────────────────
GALLERY_MAX_ATTEMPTS = 50          # 最多翻页次数
GALLERY_NO_NEW_LIMIT = 3           # 连续无新图停止

# ── 导航 ──────────────────────────────────────────────────
SKIP_URL_PATTERNS = [
    "/rent/", "/sale/", "/advice/", "/news/", "/property-profile",
    "/real-estate-", "/group/", "/new-homes", "/auction-",
    "/research/", "/living/", "/owners", "/rural", "/app/",
    "/landing/", "/house-and-land", "page=", "?ptype=",
    "/inspection-times", "displaymap", "topspot",
]

# ── 图片过滤 ──────────────────────────────────────────────
EXCLUDE_PATTERNS = [
    "icon", "logo", "map", "badge", "verified", "star",
    "rating", "placeholder", "static/media", "avatar", "agent", "agency",
]

VALID_CDN_DOMAINS = [
    "domainstatic.com.au",
    "domain.com.au",
    "au.realestate.com.au",
]

MIN_IMAGE_WIDTH = 400
MIN_IMAGE_HEIGHT = 300

# ── 输出 ──────────────────────────────────────────────────
DATA_DIR = Path("data")
DEFAULT_AREA = "sydney-nsw-2000"

# ── 筛选条件 ──────────────────────────────────────────────
FILTER_PTYPE = "apartment-unit-flat,block-of-units,new-apartments,pent-house"
FILTER_EXCLUDE_DEPOSIT_TAKEN = "1"
