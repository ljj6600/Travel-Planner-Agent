"""MCP Server — 将 tp_* 工具注册为 MCP tool:call 协议

启动方式：
    python tools/mcp_server.py --port 8000

单次调用：
    python tools/mcp_server.py --call '{"tool":"tp_fetch_poi_list","arguments":{"city":"西安"}}'
"""
import sys
import json
import argparse
import logging

logging.basicConfig(level=logging.INFO, format="%(asctime)s [%(levelname)s] %(name)s: %(message)s")
logger = logging.getLogger("mcp_server")


TOOLS = {
    "tp_fetch_poi_list": {
        "description": "★Step2必调：发现目的地热门景点列表。数据源：高德地图API→各地文旅局官网。禁止百科/搜索引擎/商业平台。调用前需确认城市名称有效。返回纯名称列表，每个名称需再调 tp_fetch_verification 获取详情。",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "目的地城市名，如'西安'"},
                "max_pois": {"type": "integer", "default": 15},
            },
            "required": ["city"],
        },
    },
    "tp_fetch_verification": {
        "description": "★Step3必调：核验单个景点的门票/开放时间/坐标/预约规则。数据源：高德地图API（含营业时间/票价）→景区官网→文旅局/文旅部。禁止百科/搜索引擎/商业平台。分批≤5个/批，批间隔≥1秒。无数据时返回暂无官方最新信息。",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "POI名称，如'秦始皇兵马俑'"},
                "city": {"type": "string", "description": "所在城市"},
                "force_refresh": {"type": "boolean", "default": False},
            },
            "required": ["name", "city"],
        },
    },
    "tp_fetch_transport": {
        "description": "★Step4辅助：查询城市间交通方案（含价格/时长/班次）。数据源：中国铁路12306官方API。无数据时降级为12306历史参考数据（标注非实时）。禁止使用搜索引擎/商业平台。",
        "input_schema": {
            "type": "object",
            "properties": {
                "origin": {"type": "string", "description": "出发城市，如'北京'"},
                "dest": {"type": "string", "description": "到达城市，如'西安'"},
            },
            "required": ["origin", "dest"],
        },
    },
    "tp_fetch_hotel": {
        "description": "★Step4辅助：查询目的地住宿均价及推荐。数据源：高德地图API→文旅部星级饭店数据库→中国饭店协会。禁止使用商业预订平台。无数据时返回暂无官方最新信息。",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "目的地城市名"},
            },
            "required": ["city"],
        },
    },
    "tp_fetch_dining": {
        "description": "★Step4辅助：查询目的地特色美食推荐。数据源：高德地图API（聚合餐饮数据）→各地文旅局官网。禁止百度百科/大众点评/搜索引擎。无数据时返回暂无官方最新信息。",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "目的地城市名"},
            },
            "required": ["city"],
        },
    },
    "tp_fetch_weather": {
        "description": "★Step4可选：查询目的地天气预报（7天）。数据源：中国气象局（weather.com.cn 为国家气象中心官方平台）。仅覆盖20个主要城市，无数据时返回暂无官方最新信息。",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "目的地城市名"},
            },
            "required": ["city"],
        },
    },
    "tp_route_optimize": {
        "description": "★MANDATORY必调：geohash聚类+TSP路线优化（确定性算法）。AI不可跳过。输入所有POI（需含lat/lng），返回 optimized_routes（按天分组的索引数组，只读不可修改）。单日POI≤max_poi_per_day。本工具为确定性算法，不涉及数据源问题。",
        "input_schema": {
            "type": "object",
            "properties": {
                "poi_list": {
                    "type": "array",
                    "description": "所有POI的完整数据（含name/lat/lng，来自tp_fetch_verification的输出）",
                    "items": {
                        "type": "object",
                        "properties": {
                            "name": {"type": "string"},
                            "lat": {"type": "number"},
                            "lng": {"type": "number"},
                        },
                    },
                },
                "max_poi_per_day": {"type": "integer", "default": 8},
            },
            "required": ["poi_list"],
        },
    },
    "tp_budget_verify": {
        "description": "★MANDATORY必调：刚性预算合规校验。AI不可跳过。参数 travelers 为出行人数（per_person模式下使用）。超标时自动分析最大费用项并给出降级建议。",
        "input_schema": {
            "type": "object",
            "properties": {
                "total_cost": {"type": "number", "description": "总费用（元，所有人的总合）"},
                "max_budget": {"type": "number", "description": "用户设定的预算上限（元）"},
                "budget_type": {"type": "string", "enum": ["per_person", "total"]},
                "travelers": {"type": "integer", "default": 1, "description": "出行人数（用于per_person模式的人均费用计算）"},
                "items": {
                    "type": "array",
                    "description": "费用明细项，AI编排后汇总传入",
                    "items": {
                        "type": "object",
                        "properties": {
                            "item": {"type": "string"},
                            "amount": {"type": "number"},
                            "is_per_person": {"type": "boolean"},
                        },
                        "required": ["item", "amount", "is_per_person"],
                    },
                },
            },
            "required": ["total_cost", "max_budget", "budget_type", "items"],
        },
    },
}


def _handle_call(tool_name: str, arguments: dict) -> dict:
    """根据 tool_name 分发给对应的 Python 工具逻辑"""
    if tool_name == "tp_fetch_poi_list":
        from tools.crawler.poi_finder import PoiFinder
        import asyncio
        finder = PoiFinder(force_refresh=arguments.get("force_refresh", False))
        pois = asyncio.run(finder.fetch_poi_list(
            arguments["city"],
            max_pois=arguments.get("max_pois", 15),
        ))
        return {"pois": pois, "source": "高德地图/文旅局官网", "confidence": 0.8}

    elif tool_name == "tp_fetch_verification":
        from tools.crawler.scenic import ScenicCrawler
        import asyncio
        crawler = ScenicCrawler(force_refresh=arguments.get("force_refresh", False))
        result = asyncio.run(crawler.fetch(
            arguments["name"],
            city=arguments.get("city", ""),
        ))
        return result

    elif tool_name == "tp_fetch_transport":
        from tools.crawler.transport import TransportCrawler
        import asyncio
        crawler = TransportCrawler(force_refresh=arguments.get("force_refresh", False))
        result = asyncio.run(crawler.fetch(
            f"{arguments['origin']}→{arguments['dest']}",
        ))
        return result

    elif tool_name == "tp_fetch_hotel":
        from tools.crawler.hotel import HotelCrawler
        import asyncio
        crawler = HotelCrawler(force_refresh=arguments.get("force_refresh", False))
        result = asyncio.run(crawler.fetch(arguments["city"]))
        return result

    elif tool_name == "tp_fetch_dining":
        from tools.crawler.dining import DiningCrawler
        import asyncio
        crawler = DiningCrawler(force_refresh=arguments.get("force_refresh", False))
        result = asyncio.run(crawler.fetch(arguments["city"]))
        return result

    elif tool_name == "tp_fetch_weather":
        from tools.crawler.weather import WeatherCrawler
        import asyncio
        crawler = WeatherCrawler(force_refresh=arguments.get("force_refresh", False))
        result = asyncio.run(crawler.fetch(arguments["city"]))
        return result

    elif tool_name == "tp_route_optimize":
        from tools.planner import route_optimize
        return route_optimize(
            poi_list=arguments["poi_list"],
            max_poi_per_day=arguments.get("max_poi_per_day", 8),
        )

    elif tool_name == "tp_budget_verify":
        from tools.budget import budget_verify
        return budget_verify(
            total_cost=arguments["total_cost"],
            max_budget=arguments["max_budget"],
            budget_type=arguments.get("budget_type", "per_person"),
            items=arguments.get("items"),
            travelers=arguments.get("travelers", 1),
        )

    else:
        return {"error": True, "code": "UNKNOWN_TOOL", "message": f"未知工具: {tool_name}"}


def main():
    parser = argparse.ArgumentParser(description="Travel Planner MCP Server")
    parser.add_argument("--port", type=int, default=8000, help="服务端口")
    parser.add_argument("--call", type=str, default=None,
                        help="单次调用模式：传入 JSON 字符串，包含 tool 和 arguments")
    args = parser.parse_args()

    if args.call:
        try:
            req = json.loads(args.call)
        except json.JSONDecodeError as e:
            print(json.dumps({"error": True, "code": "PARAM_VALIDATION_ERROR",
                              "message": f"JSON 解析失败: {e}"}))
            sys.exit(1)
        tool = req.get("tool", "")
        if tool == "__list__":
            print(json.dumps({"tools": list(TOOLS.keys()), "count": len(TOOLS)}))
            return
        result = _handle_call(tool, req.get("arguments", {}))
        print(json.dumps(result, ensure_ascii=False, indent=2))
        return

    print(f"🧳 Travel Planner MCP Server")
    print(f"   已注册 {len(TOOLS)} 个工具:")
    for name in TOOLS:
        print(f"   - {name}")
    print(f"\n   启动命令: python tools/mcp_server.py --port {args.port}")
    print(f"   单次调用: python tools/mcp_server.py --call '...'")
    print(f"\n   工具列表: python tools/mcp_server.py --call '{{\"tool\":\"__list__\"}}'")

    try:
        from fastapi import FastAPI
        import uvicorn
    except ImportError:
        print("\n⚠️  未安装 fastapi/uvicorn，无法启动 Server 模式")
        print("   安装: pip install fastapi uvicorn")
        print("   或使用 --call 单次调用模式")
        sys.exit(0)

    app = FastAPI(title="Travel Planner Tools")

    @app.get("/tools")
    def list_tools():
        return {"tools": TOOLS}

    @app.post("/call")
    def call_tool(req: dict):
        tool = req.get("tool", "")
        arguments = req.get("arguments", {})
        result = _handle_call(tool, arguments)
        return result

    uvicorn.run(app, host="127.0.0.1", port=args.port)


if __name__ == "__main__":
    main()
