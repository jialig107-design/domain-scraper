# 开发指南

## 环境搭建

### 前置要求

- macOS（本机 Chrome 反爬策略仅在此平台验证）
- Python 3.9+
- Google Chrome（`/Applications/Google Chrome.app`）

### 安装

```bash
# 1. 安装 Python 依赖
pip3 install -r requirements.txt

# 2. 安装 Playwright Chromium
python3 -m playwright install chromium

# 3. 验证环境
python3 -c "import playwright; import requests; import bs4; print('OK')"
```

> **注意：** 本项目使用 macOS Command Line Tools 自带的 Python 3.9：
> `/Library/Developer/CommandLineTools/Library/Frameworks/Python3.framework/Versions/3.9/Resources/Python.app/Contents/MacOS/Python`

## 项目结构

```
Domain/
├── main.py                  # 入口
├── config.py                # 全局配置（修改爬取行为从这里开始）
├── requirements.txt         # 依赖清单
│
├── src/                     # 核心源码
│   ├── browser.py           # Chrome 浏览器管理（反爬虫层）
│   ├── navigator.py         # 页面导航与链接提取（爬取层）
│   ├── gallery.py           # 相册翻页与图片提取（爬取层）
│   ├── filters.py           # 图片过滤规则（爬取层）
│   ├── downloader.py        # HTTP 图片下载（基础设施层）
│   ├── storage.py           # 文件系统管理（基础设施层）
│   └── pipeline.py          # 流程编排器（管道层）
│
├── cli/                     # 命令行接口
│   └── args.py              # 参数解析
│
├── archive/                 # 历史实验脚本（仅参考）
├── data/                    # 运行时数据
│   ├── chrome_profile/      # Chrome 持久化用户目录
│   └── round_*/             # 各轮次爬取结果
│
├── .claude/agents/          # Claude Code agent 定义
├── ARCHITECTURE.md          # 架构文档
├── DEVELOPMENT.md           # 本文件
├── ROADMAP.md               # 路线图
└── CHANGELOG.md             # 变更日志
```

## 开发规范

### 模块耦合规则

```
✅ 允许的依赖方向：
  pipeline → navigator / gallery / downloader / storage
  navigator / gallery → browser
  所有模块 → config

❌ 禁止的依赖方向：
  browser → navigator (底层不能依赖上层)
  navigator → gallery (同层模块不能互相依赖)
  filters → browser (纯逻辑不能依赖 IO)
```

### 代码风格

- **类型注解：** 所有函数签名必须包含类型注解（使用 `from __future__ import annotations` 兼容 3.9）
- **文档字符串：** 每个模块文件头部有一个职责说明，包含"职责/依赖/被依赖"三要素
- **命名：** 类用 PascalCase，函数/变量用 snake_case，私有方法前缀 `_`
- **导入顺序：** `__future__` → 标准库 → 第三方库 → 本地模块

### 修改指南

| 想要... | 修改哪个文件 |
|---------|------------|
| 调整爬取延时 | `config.py` |
| 修改图片过滤规则 | `src/filters.py` 或 `config.py`（添加排除模式） |
| 更换反爬策略 | `src/browser.py`（保持接口不变） |
| 适配新网站 | 新建 Navigator + Gallery 子类 |
| 修改输出目录结构 | `src/storage.py` |
| 添加新 CLI 参数 | `cli/args.py` + `config.py` |

### 测试

```bash
# 快速爬取 3 套验证
python3 main.py --area sydney-nsw-2000 --max-properties 3

# 验证模块导入
python3 -c "
from src.filters import ImageFilter
from src.storage import StorageManager
print('OK')
"
```

### Git 规范

- **分支：** `feature/<name>` → `main`
- **提交信息：** `<type>: <描述>`（type: feat/fix/refactor/docs/chore）
- **不提交：** `data/chrome_profile/`、`data/round_*/`、`.DS_Store`

## 调试技巧

### 反爬虫被阻止时

1. 检查 Chrome 是否被其他程序占用
2. 关闭 Chrome，删除 `data/chrome_profile/`，重新运行
3. 手动在浏览器中完成 Akamai 验证
4. `config.py` 中增加 `PAGE_LOAD_DELAY` 范围

### 图片提取不全时

1. 检查 `GALLERY_MAX_ATTEMPTS` 和 `GALLERY_NO_NEW_LIMIT` 配置
2. 用 `await page.content()` 打印 DOM 分析
3. 检查图片 CDN 域名是否在 `VALID_CDN_DOMAINS` 中
