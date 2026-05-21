# 路线图

## v1.0 — 当前版本 ✅

- [x] 绕过 Akamai 反爬虫（本机 Chrome + 持久化 profile）
- [x] 渐进式页面导航（主页 → 搜索 → 筛选）
- [x] 房源列表 URL 提取（正则模式匹配）
- [x] 相册翻页图片提取（ArrowRight 键盘导航）
- [x] 多级图片过滤（CDN 白名单、alt 文本、尺寸、URL 模式）
- [x] 按轮次/房源组织输出目录
- [x] CLI 参数接口（area, max-pages, max-properties, round-id）
- [x] 四层模块化架构（基础设施 → 反爬虫 → 爬取 → 管道 → 接口）
- [x] Claude Code Agent 封装（`.claude/agents/domain-scraper.md`）

## v1.1 — 质量增强

- [ ] 单元测试覆盖（Filter 模块测试套件）
- [ ] 重试机制（失败的图片自动重试 3 次）
- [ ] 进度持久化（中断后可续传，跳过已爬取的房源）
- [ ] 结构化日志（JSON 格式，含时间戳和模块名）
- [ ] 爬取统计报告（房源数、图片数、成功率、耗时）

## v1.2 — 功能扩展

- [ ] 多地区批量爬取（`--areas sydney,melbourne,brisbane`）
- [ ] 出售房源支持（当前仅租房，加入 `--listing-type rent/sale`）
- [ ] 房源元数据提取（价格、卧室数、卫生间数、地址、中介名）
- [ ] CSV/JSON 导出（元数据 + 图片路径）
- [ ] 去重检查（跳过已在其他轮次中爬取过的房源）

## v2.0 — 平台化

- [ ] 配置驱动架构（YAML/JSON 配置文件替代硬编码）
- [ ] 多网站适配器抽象（BaseScraper → DomainScraper / RealEstateScraper / ZillowScraper）
- [ ] 插件化过滤器（自定义过滤规则通过配置文件注入）
- [ ] Web Dashboard（Flask/FastAPI 后端，实时查看爬取进度）
- [ ] 定时任务调度（CRON 集成，自动周期性爬取）

## v3.0 — 智能化

- [ ] AI 图片分类（自动识别卧室/客厅/厨房/卫生间/阳台等房间类型）
- [ ] 图片质量评分（自动跳过模糊、过暗、重复图片）
- [ ] 异常检测（自动感知网站结构变化并报警）
- [ ] 自适应反爬（根据拦截模式自动切换策略）

## 技术债务

- [ ] Python 3.9 `from __future__ import annotations` 在升级到 3.10+ 后可移除
- [ ] `archive/` 目录中的历史实验脚本需要整理或删除
- [ ] 浏览器 page 对象在多处透传，考虑封装为 Context 对象
- [ ] `config.py` 随着配置增多可能需要拆分为多个配置文件
