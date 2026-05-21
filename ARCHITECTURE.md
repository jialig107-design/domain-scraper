# 架构文档

## 分层架构

项目采用**四层分层架构**，每层只依赖其下层，层间通过明确的接口通信。

```
┌──────────────────────────────────────────────────────────────┐
│                    接口层 (Interface)                         │
│  main.py          cli/args.py                                │
│  入口 + 参数解析  无业务逻辑，仅接线                           │
├──────────────────────────────────────────────────────────────┤
│                    管道层 (Pipeline)                          │
│  src/pipeline.py                                             │
│  编排器：串联所有模块，定义爬取流程 DAG                        │
├───────────────┬──────────────────┬───────────────────────────┤
│   导航 (Nav)   │   提取 (Extract)  │   下载 (Download)          │
│ src/navigator │ src/gallery      │ src/downloader            │
│ src/filters   │                  │                           │
├───────────────┴──────────────────┴───────────────────────────┤
│                    反爬虫层 (Anti-Bot)                        │
│  src/browser.py                                              │
│  Chrome 持久化上下文 — 唯一能绕过 Akamai 的入口                │
├──────────────────────────────────────────────────────────────┤
│                    基础设施层 (Infrastructure)                 │
│  config.py       src/storage.py                              │
│  全局配置常量     文件系统管理                                 │
└──────────────────────────────────────────────────────────────┘
```

## 依赖关系图

```
main.py
  └─ cli/args.py ────────────────── (argparse)
  └─ src/pipeline.py
       ├─ src/browser.py ─────────── (config.py, playwright)
       ├─ src/navigator.py ──────── (config.py, playwright)
       ├─ src/gallery.py ────────── (config.py, src/filters.py, bs4)
       ├─ src/filters.py ────────── (config.py)
       ├─ src/downloader.py ─────── (config.py, requests)
       └─ src/storage.py ────────── (config.py)
```

**规则：**
- 每行 `───` 表示"依赖"关系，箭头左侧依赖右侧
- `config.py` 被所有模块依赖，但自身零依赖
- 同层模块之间**无直接依赖**（如 navigator 不依赖 gallery）
- pipeline 是唯一拥有"全局视角"的模块

## 模块职责说明

### 基础设施层

| 模块 | 职责 | 对外接口 |
|------|------|----------|
| `config.py` | 集中管理所有常量和配置 | 模块级常量 |
| `src/storage.py` | 创建 round/property 目录，查询已有文件 | `StorageManager` |

### 反爬虫层

| 模块 | 职责 | 对外接口 |
|------|------|----------|
| `src/browser.py` | 启动本机 Chrome（持久化 profile），管理页面，关闭弹窗 | `BrowserManager` |

为什么这是独立一层：Chrome 启动策略是反爬虫的核心决策点。更换反爬方案（如切换到代理池、指纹浏览器集群）只需替换此模块。

### 爬取层

| 模块 | 职责 | 对外接口 |
|------|------|----------|
| `src/navigator.py` | 渐进式页面导航、房源 URL 提取、分页 | `Navigator` |
| `src/gallery.py` | 打开相册、翻页、从 DOM 提取图片 URL | `GalleryExtractor` |
| `src/filters.py` | 图片 URL 验证、展示图判断、尺寸过滤 | `ImageFilter` |

Navigator 和 Gallery 都依赖 Browser，但彼此无依赖。Filter 是纯函数模块，可独立单元测试。

### 管道层

| 模块 | 职责 | 对外接口 |
|------|------|----------|
| `src/pipeline.py` | 按顺序编排整个爬取流程，处理异常和分页 | `ScrapePipeline.run()` |

Pipeline 是唯一了解"完整流程"的模块。添加新步骤（如数据去重、质量检查）只修改此模块。

### 接口层

| 模块 | 职责 | 对外接口 |
|------|------|----------|
| `main.py` | 程序入口，实例化 Pipeline 并调用 | `main()` |
| `cli/args.py` | 解析命令行参数 | `parse_args()` |

## 数据流

```
CLI args ──→ Pipeline ──→ Navigator ──→ Browser ──→ Chrome
                 │              │
                 │              └──→ 房源 URL 列表
                 │
                 ├──→ Gallery ──→ Browser ──→ Chrome
                 │       │
                 │       └──→ ImageFilter ──→ 过滤后 URL 列表
                 │
                 ├──→ Downloader ──→ HTTP ──→ 本地文件
                 │
                 └──→ Storage ──→ data/round_N/property_M/
```

## 扩展点

| 需求 | 影响范围 | 改动方式 |
|------|----------|----------|
| 新目标网站 | Navigator + Gallery + Filter + config | 新建子类或注入不同配置 |
| 新反爬策略 | 仅 Browser | 替换 BrowserManager 实现 |
| 新图片格式 | 仅 Downloader | 添加 Content-Type 映射 |
| 新过滤规则 | 仅 Filter | 添加规则方法 |
| 新输出格式 | 仅 Storage | 扩展 StorageManager |
| 分布式爬取 | Pipeline + Browser | Pipeline 改为任务队列，Browser 支持多实例 |

## 设计原则

1. **单一职责** — 每个模块只做一件事，模块描述可写在一行内
2. **依赖倒置** — 上层依赖接口，不依赖实现细节（如 Pipeline 依赖 Navigator 类而非其内部实现）
3. **配置集中** — 所有魔法数字和字符串在 `config.py` 中唯一
4. **无环依赖** — 依赖关系图单向，无循环
5. **可测试性** — Filter 纯函数可单测，Pipeline 可注入 mock 模块
