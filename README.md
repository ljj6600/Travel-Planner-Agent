<<<<<<< HEAD
# Travel-Planner-Agent
**Travel Planner Agent** 是一个由 **AI 主导 + 工具增强** 的智能旅行规划系统。用户通过自然语言说出旅行想法，AI 代理自动完成参数收集、真实数据爬取、路线优化、预算校验、行程编排和输出生成的全流程。
=======
# 🧳 智能旅行规划 Agent v2

一款 **AI 主导 + 工具增强** 的智能旅行规划 Agent，适配 Claude Code / OpenCode 等平台的命令调用范式。

**核心流程：** 用户自然语言 → AI 解析意图 → 按需调用 `tp_*` Python 工具（真实官网数据爬取 + 确定性算法）→ AI 编排行程 → 输出 Markdown / HTML

---

## 架构

```
用户自然语言命令 → AI Agent → 按需调用 tp_* 工具 → 结构化输出
                              │
                              ├─ tp_fetch_poi_list     (实时发现景点)
                              ├─ tp_fetch_verification (核验门票/开放时间)
                              ├─ tp_fetch_transport    (交通方案)
                              ├─ tp_fetch_hotel        (住宿推荐)
                              ├─ tp_fetch_dining       (美食推荐)
                              ├─ tp_fetch_weather      (天气预报)
                              ├─ tp_route_optimize     (TSP路线优化 ★必调)
                              └─ tp_budget_verify      (刚性预算校验 ★必调)
```

## 快速开始

### 前提

- **Python 3.10+**
- 安装依赖：`pip install pydantic httpx beautifulsoup4 lxml pyyaml ortools geohash`

### 启动 MCP Server（首选）

```bash
python tools/mcp_server.py --port 8000
```

MCP Server 启动后注册 8 个工具，AI Agent 可通过 tool:call 协议调用。

### CLI 降级模式（MCP 不可用时）

```bash
# 简单参数
travel-planner-tools fetch-poi-list --city 西安

# 复杂参数（--stdin 传入 JSON）
travel-planner-tools route-optimize --stdin '{"poi_list":[{"name":"城墙","lat":34.26,"lng":108.94}]}'
travel-planner-tools budget-verify --stdin '{"total_cost":3350,"max_budget":3500,"budget_type":"per_person","items":[]}'
```

### 单次调用模式（调试用）

```bash
python tools/mcp_server.py --call '{"tool":"tp_budget_verify","arguments":{"total_cost":3350,"max_budget":3500,"budget_type":"per_person","items":[]}}'
python tools/mcp_server.py --call '{"tool":"__list__"}'
```

---

## 工具清单

| 工具 | 输入 | 输出 | 说明 |
|:-----|:------|:------|:------|
| `tp_fetch_poi_list` | `city`, `max_pois` | `pois[]`, `source` | 实时发现目的地热门景点 |
| `tp_fetch_verification` | `name`, `city`, `force_refresh` | 门票/时间/坐标/预约 | 三级降级链核验 |
| `tp_fetch_transport` | `origin`, `dest` | 交通方案/价格/时长 | 搜索引擎 + 已知线路兜底 |
| `tp_fetch_hotel` | `city` | 住宿均价/推荐 | 搜索引擎 + 城市分档 |
| `tp_fetch_dining` | `city` | 美食推荐 | 百度百科 → 搜索引擎 |
| `tp_fetch_weather` | `city` | 天气预报 | 天气网 → wttr.in |
| `tp_route_optimize` ★ | `poi_list[]`, `max_poi_per_day` | 最优路线/天数 | geohash 聚类 + OR-Tools TSP |
| `tp_budget_verify` ★ | `total_cost`, `max_budget`, `budget_type`, `items[]` | 合规标记/超标建议 | 刚性校验，结果只读 |

> ★ = 必调工具，AI 不可跳过，结果不可篡改

---

## 项目结构

```
travel-planner/
├── tools/                   # 无状态工具包（AI 调用入口）
│   ├── mcp_server.py        # MCP Server（首选调用模式）
│   ├── planner.py           # tp_route_optimize（聚类+TSP）
│   ├── budget.py            # tp_budget_verify（刚性校验）
│   └── crawler/             # 实时数据爬取
│       ├── base.py          # 基类（缓存/反爬/限流）
│       ├── scenic.py        # → tp_fetch_verification
│       ├── transport.py     # → tp_fetch_transport
│       ├── hotel.py         # → tp_fetch_hotel
│       ├── dining.py        # → tp_fetch_dining
│       ├── weather.py       # → tp_fetch_weather
│       ├── poi_finder.py    # → tp_fetch_poi_list
│       └── sources.yaml     # 官方数据源配置
├── models/                  # Pydantic 数据契约
├── cache/                   # 爬虫缓存
├── renderer/                # 可选 HTML 渲染器
├── tests/                   # 52 个测试用例
│   ├── tools/               # 工具单元测试
│   ├── crawler/             # 爬虫测试
│   └── engine/              # 保留的旧测试（已适配）
├── travel-planner-tools     # CLI 包装器（bash）
├── travel-planner-tools.bat # CLI 包装器（Windows）
└── README.md
```

## 开发

```bash
# 运行全部测试
python -m pytest tests/ -v

# 清理爬虫缓存
python -c "from tools.crawler.base import clean_expired_cache; clean_expired_cache(force=True)"
```

## 核心原则

- **AI 主导 + 工具增强** — AI 负责意图理解、逻辑决策，Python 作为工具被 AI 调用
- **真实数据优先** — 所有数据点标注官方来源，禁止纯生成式编造
- **预算刚性约束** — `tp_budget_verify` 强制校验总花费 ≤ 预算
- **路线最优** — `tp_route_optimize` 确保每日路线地理最优
- **强可解释性** — 每个行程节点附带时间/地理/预算逻辑解释
- **渲染与业务解耦** — Markdown 由 AI 直接生成，HTML 可选调用渲染器
>>>>>>> 66e8929 (feat: Travel Planner Agent v2 - AI-driven travel planning toolkit)
