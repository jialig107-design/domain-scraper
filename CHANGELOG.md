# 变更日志

## [1.0.0] — 2026-05-21

### 新增
- 四层模块化架构：基础设施层 / 反爬虫层 / 爬取层 / 管道层 / 接口层
- `config.py` — 全局配置集中管理
- `src/storage.py` — 文件系统存储管理
- `src/downloader.py` — HTTP 图片下载器（Content-Type 检测 + 断点跳过）
- `src/browser.py` — Chrome 浏览器生命周期管理（持久化 profile 反爬）
- `src/navigator.py` — 渐进式页面导航与房源 URL 提取
- `src/gallery.py` — 相册翻页图片提取（ArrowRight 键盘导航）
- `src/filters.py` — 三级图片过滤（CDN/alt/尺寸）
- `src/pipeline.py` — 爬取流程编排器
- `cli/args.py` — CLI 参数解析
- `main.py` — 统一入口
- `.gitignore` — Python/IDE/OS/敏感文件排除
- `ARCHITECTURE.md` — 分层架构图、依赖关系图、模块职责表、数据流图
- `DEVELOPMENT.md` — 开发环境搭建、编码规范、调试技巧
- `ROADMAP.md` — v1.0～v3.0 路线图
- `CHANGELOG.md` — 本文件
- `archive/` — 历史实验脚本归档

### 变更
- Agent 定义更新为指向 `main.py`（原 `domain_scraper_chrome.py`）
- README 更新为反映新模块化结构

### 移除
- 无（所有旧脚本移至 `archive/` 保留）

---

## [0.4.0] — 2026-05-20

### 新增
- `domain_scraper_chrome.py` — 首个绕过 Akamai 的工作版本
- 本机 Chrome + `launch_persistent_context` 反爬策略
- 渐进式导航（主页 → 点击链接 → 搜索页）
- 相册键盘导航图片提取
- 图片过滤（CDN 白名单 + alt 文本 + 尺寸）

---

## [0.1.0 ~ 0.3.0] — 2026-05-14

### 实验（均失败）
- `domain_scraper.py` — 直接 HTTP 请求 → 403
- `domain_scraper_v2.py` — Playwright 无头 → Access Denied
- `domain_scraper_v3.py` — Playwright + stealth → Access Denied
- `domain_scraper_v4.py` — Selenium + stealth → Access Denied
- `domain_retry_scraper.py` — undetected-chromedriver → ARM Mac 不兼容
- `domain_selenium_retry.py` — 多种 Selenium 配置实验
- `test_chrome.py` — Chrome 连通性验证脚本
