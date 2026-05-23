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
        "description": "实时发现目的地热门景点列表",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "城市名"},
                "max_pois": {"type": "integer", "default": 15},
            },
            "required": ["city"],
        },
    },
    "tp_fetch_verification": {
        "description": "核验单个景点的门票/开放时间/坐标/预约规则（三级降级链）",
        "input_schema": {
            "type": "object",
            "properties": {
                "name": {"type": "string", "description": "POI名称"},
                "city": {"type": "string", "description": "所在城市"},
                "force_refresh": {"type": "boolean", "default": False},
            },
            "required": ["name", "city"],
        },
    },
    "tp_fetch_transport": {
        "description": "查询城市间交通方案（含价格/时长/班次）",
        "input_schema": {
            "type": "object",
            "properties": {
                "origin": {"type": "string", "description": "出发城市"},
                "dest": {"type": "string", "description": "到达城市"},
            },
            "required": ["origin", "dest"],
        },
    },
    "tp_fetch_hotel": {
        "description": "查询目的地住宿均价及推荐",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "城市名"},
            },
            "required": ["city"],
        },
    },
    "tp_fetch_dining": {
        "description": "查询目的地特色美食推荐",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "城市名"},
            },
            "required": ["city"],
        },
    },
    "tp_fetch_weather": {
        "description": "查询目的地天气预报",
        "input_schema": {
            "type": "object",
            "properties": {
                "city": {"type": "string", "description": "城市名"},
            },
            "required": ["city"],
        },
    },
    "tp_route_optimize": {
        "description": "geohash聚类+TSP路线优化（确定性算法，AI必调）",
        "input_schema": {
            "type": "object",
            "properties": {
                "poi_list": {
                    "type": "array",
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
        "description": "刚性预算合规校验（AI必调，结果不可修改）",
        "input_schema": {
            "type": "object",
            "properties": {
                "total_cost": {"type": "number"},
                "max_budget": {"type": "number"},
                "budget_type": {"type": "string", "enum": ["per_person", "total"]},
                "items": {
                    "type": "array",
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
        return {"pois": pois, "source": "马蜂窝/百科/搜索引擎", "confidence": 0.9}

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
        )

    else:
        return {"error": True, "code": "UNKNOWN_TOOL", "message": f"未知工具: {tool_name}"}


def _try_import(name: str) -> bool:
    """测试某个工具依赖是否可导入"""
    try:
        _handle_call(name, {"city": "测试", "origin": "测试", "dest": "测试",
                            "name": "测试", "total_cost": 100, "max_budget": 100,
                            "budget_type": "per_person", "items": [],
                            "poi_list": [{"name": "测试", "lat": 0, "lng": 0}]})
        return True
    except Exception:
        return False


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

    uvicorn.run(app, host="0.0.0.0", port=args.port)


if __name__ == "__main__":
    main()
