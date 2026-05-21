# Domain.com.au 房源图片爬虫

爬取 [Domain.com.au](https://www.domain.com.au) 指定地区的租房公寓房源展示图片。

## 项目特点

- **绕过反爬虫** — 使用本机 Chrome 持久化 profile，通过 Akamai 检测
- **智能过滤** — 三级过滤（CDN 白名单 + alt 文本 + 尺寸），只保留房源展示图
- **模块化架构** — 四层分层设计（基础设施 → 反爬虫 → 爬取 → 管道），低耦合
- **数据组织** — 按轮次/房源自动组织目录，不覆盖已有数据
- **断点续传** — 自动跳过已下载的图片

## 快速开始

```bash
# 安装依赖
pip3 install -r requirements.txt
python3 -m playwright install chromium

# 爬取 Sydney，3 套房源（默认）
python3 main.py --area sydney-nsw-2000 --max-properties 3

# 爬取 Melbourne，5 套房源
python3 main.py --area melbourne-vic-3000 --max-properties 5
```

## 命令行参数

| 参数 | 默认值 | 说明 |
|------|--------|------|
| `--area` | `sydney-nsw-2000` | 搜索地区（suburb-state-postcode） |
| `--max-properties` | 全部 | 最大房源数 |
| `--max-pages` | 全部 | 最大列表页数 |
| `--round-id` | 时间戳 | 轮次标识 |

## 常用地区

| 城市 | area 参数 |
|------|-----------|
| Sydney | `sydney-nsw-2000` |
| Melbourne | `melbourne-vic-3000` |
| Brisbane | `brisbane-city-qld-4000` |
| Perth | `perth-wa-6000` |
| Adelaide | `adelaide-sa-5000` |
| Wollongong | `wollongong-nsw-2500` |

## 输出结构

```
data/
└── round_20260521_120000/
    ├── property_1/
    │   ├── image_1.webp
    │   ├── image_2.webp
    │   └── ...
    ├── property_2/
    │   └── ...
    └── ...
```

## 项目架构

```
main.py                  # 入口
config.py                # 全局配置
cli/args.py              # CLI 参数解析
src/
├── browser.py           # Chrome 浏览器管理（反爬虫层）
├── navigator.py         # 页面导航与链接提取（爬取层）
├── gallery.py           # 相册翻页与图片提取（爬取层）
├── filters.py           # 图片过滤规则（爬取层）
├── downloader.py        # HTTP 图片下载（基础设施层）
├── storage.py           # 文件系统管理（基础设施层）
└── pipeline.py          # 流程编排器（管道层）
```

详细架构说明见 [ARCHITECTURE.md](ARCHITECTURE.md)。

## 文档

- [ARCHITECTURE.md](ARCHITECTURE.md) — 架构设计、模块职责、依赖关系图
- [DEVELOPMENT.md](DEVELOPMENT.md) — 开发环境搭建、编码规范、调试技巧
- [ROADMAP.md](ROADMAP.md) — 版本路线图
- [CHANGELOG.md](CHANGELOG.md) — 变更日志

## 前置条件

- macOS（本机 Chrome 反爬策略在此验证）
- Google Chrome 已安装
- Python 3.9+

## 技术栈

- **Playwright** — 浏览器自动化（真实 Chrome 启动）
- **BeautifulSoup** — HTML 解析
- **Requests** — HTTP 图片下载

## 注意事项

- 启动时会打开 Chrome 浏览器窗口（必须可见，否则被反爬虫阻止）
- 如遇 Akamai 人机验证，脚本会暂停等待手动完成
- 请遵守网站服务条款，控制爬取频率

## License

MIT
