# Travel Planner Agent v2 — AI 驱动构建成果说明

## 项目概述

**Travel Planner Agent** 是一个由 **AI 主导 + 工具增强** 的智能旅行规划系统。用户通过自然语言说出旅行想法，AI 代理自动完成参数收集、真实数据爬取、路线优化、预算校验、行程编排和输出生成的全流程。

项目从 v1（Python 全权编排 + Node.js 管道渲染）全面重构为 v2（AI Agent 主导 + Python 工具兜底），适配 Claude Code / OpenCode 等 AI 代码平台的命令调用范式。

---

## 一、AI / Agent 驱动的核心成果

### 1. 确立「AI 主导 + 工具兜底」架构范式

将传统「全在 Python 里写死」的单体应用，重构为**双层架构**：

```
AI Agent（大脑层）              Python 工具（执行层）
─────────────────               ─────────────────
· 自然语言意图理解               · tp_fetch_poi_list（实时爬取景点）
· 交互式参数收集                 · tp_fetch_verification（三级核验链）
· 行程逻辑编排                   · tp_route_optimize（TSP 路线优化）
· reasoning 可解释生成           · tp_budget_verify（刚性预算校验）
· 7 段结构化 Markdown 输出       · tp_fetch_transport/hotel/dining/weather
```

**关键不同：** AI 负责「做什么、为什么做」，Python 工具只负责「正确执行、保证真实」。这是与普通 API 调用的本质区别——AI 有完整的决策权和解释能力。

### 2. 构建 8 个无状态、可独立调用的 AI 工具

每个工具遵循严格契约：**无状态、单次调用、纯 JSON 返回、不反向控制 AI 流程**。

| 工具 | 职责 | 技术实现 |
|:-----|:------|:---------|
| `tp_fetch_poi_list` | 发现目的地热门景点 | 多源搜索引擎爬取（马蜂窝/百度百科/Bing）|
| `tp_fetch_verification` | 核验门票/坐标/时间 | 三级降级链（官网→百科→搜索）|
| `tp_fetch_transport` | 跨城交通方案 | 搜索引擎 + 内建已知线路数据兜底 |
| `tp_route_optimize` | 地理聚类 + 路线优化 | geohash 聚类 + OR-Tools TSP（贪心降级）|
| `tp_budget_verify` | 刚性预算合规校验 | 确定性算法 + 分项分析 + 自动降级建议 |

### 3. 双模式工具暴露机制（MCP + CLI）

AI 通过 MCP 协议（首选）或 CLI 降级（备用）调用工具，无需修改工具代码：

```
# MCP Server（AI 平台直接 tool:call）
python tools/mcp_server.py --port 8000
→ 注册 8 个 tp_* 工具，AI 自动发现并调用

# CLI 降级（MCP 不可用时）
travel-planner-tools budget-verify --stdin '{"total_cost":2850,"max_budget":3000,...}'
→ 完全相同的数据格式，AI 解析逻辑无差异
```

### 4. 可交付的端到端成果

已完成一次完整的端到端旅行规划（广州→重庆，5天，3000元预算，人文历史风格），输出：

- **Markdown**（7 段结构化：总览/交通/住宿/每日行程/预算/路线/贴士）
- **HTML5**（内联 CSS 响应式布局，零外部依赖，浏览器直接打开）

---

## 二、技术亮点

### 2.1 从 3,078 行 Python 单体到 16 个模块的 AI 工具集

| 变化 | v1（重构前） | v2（重构后） |
|:-----|:-------------|:-------------|
| 编排方 | `main.py` 全权编排（428行） | AI Agent 主导 |
| 入口 | CLI 参数解析 | 自然语言问答 |
| 路线优化 | 自动执行 | AI 调用 `tp_route_optimize` |
| 预算 | 自动计算+调整 | AI 汇总 + `tp_budget_verify` 强制校验 |
| 节点解释 | 硬编码模板 | AI 按上下文生成 reasoning |
| 渲染 | Node.js 管道必选 | 可选降级 |
| 代码量 | 3,078 行 engine/ 目录 | 精简为 16 个无状态工具文件 |

### 2.2 真实数据优先（禁止 AI 编造）

通过三级降级链确保数据可追溯：
1. 景区官网 → 2. 百度百科 → 3. 搜索引擎（通用搜索兜底）

所有输出数据点标注 `source_label`，用户可追溯到数据来源。

### 2.3 双确定性算法兜底

- **路线优化：** OR-Tools TSP + 贪心最近邻降级，保证不走回头路
- **预算校验：** 刚性合规算法，结果只读，AI 不可篡改

### 2.4 测试覆盖

52 个测试用例全部通过（pytest），覆盖：
- 工具单元测试（tp_route_optimize、tp_budget_verify）
- 爬虫模块测试（缓存/反爬/价格解析）
- 集成测试（工具调用全流程）

---

## 三、项目文件结构

```
travel-planner/
├── tools/                    # AI 工具集（核心）
│   ├── mcp_server.py         # MCP Server（8 工具注册）
│   ├── planner.py            # tp_route_optimize
│   ├── budget.py             # tp_budget_verify
│   └── crawler/              # 8 个爬虫工具 + sources.yaml
├── models/                   # Pydantic 数据契约
├── renderer/                 # 可选 HTML 渲染器
├── travel-planner-tools      # CLI 包装器（bash + Windows）
├── docs/
│   ├── specs/                # 完整设计文档（v2）
│   └── plans/                # 实施计划
├── output/                   # 输出目录
└── tests/                    # 52 个测试
```

---

## 四、项目价值

1. **模式创新：** 从「应用内写死逻辑」到「AI 大脑 + 工具肌肉」的架构范式，可复用于其他垂直领域（如出行规划、教育课程编排、医疗问诊流程）
2. **数据真实：** 通过工具硬约束 + 三级降级链，解决了 AI 编造数据的行业痛点
3. **平台兼容：** MCP 标准协议适配主流 AI 代码平台，CLI 降级覆盖所有环境
4. **低维护：** 无状态工具集 = 独立测试、独立部署、独立升级

---

> **申请方：** Reasonix  
> **项目地址：** D:\ReasonixProjects\travel-planner  
> **运行验证：** `python -m pytest tests/ -v` （52 passed）  
> **输出样例：** `output/广州-重庆-5日人文历史之旅.md` + `.html`
