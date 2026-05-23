#!/usr/bin/env python
"""爬虫调试入口：单独测试某个爬虫的数据获取

用法:
    python -m engine.crawler.debug --city 西安 --poi 兵马俑 --source scenic
    python -m engine.crawler.debug --city 西安 --source poi_finder
    python -m engine.crawler.debug --city 成都 --source weather
"""
import asyncio
import json
import argparse
import logging
from datetime import datetime

logging.basicConfig(
    level=logging.INFO,
    format="%(asctime)s [%(levelname)s] %(name)s: %(message)s",
)


async def debug():
    parser = argparse.ArgumentParser(description="爬虫调试工具")
    parser.add_argument("--city", required=True, help="城市名")
    parser.add_argument("--poi", default="", help="POI 名称（可选）")
    parser.add_argument("--source", default="scenic",
                        choices=["poi_finder", "scenic", "transport", "weather", "hotel", "dining"])
    parser.add_argument("--force-refresh", action="store_true", help="强制刷新（跳过缓存）")
    args = parser.parse_args()

    from .poi_finder import PoiFinder
    from .scenic import ScenicCrawler
    from .transport import TransportCrawler
    from .weather import WeatherCrawler
    from .hotel import HotelCrawler
    from .dining import DiningCrawler

    print(f"🔍 调试模式: source={args.source}, city={args.city}, poi={args.poi or '无'}")
    print(f"⏱  时间: {datetime.now().isoformat()}")
    print(f"{'='*60}")

    if args.source == "poi_finder":
        c = PoiFinder(force_refresh=args.force_refresh)
        result = await c.fetch_poi_list(args.city)
        print(f"✅ POI 列表 ({len(result)} 个):")
        for i, name in enumerate(result, 1):
            print(f"  {i}. {name}")

    elif args.source == "scenic":
        if not args.poi:
            print("❌ --poi 参数必填")
            return
        c = ScenicCrawler(force_refresh=args.force_refresh)
        result = await c.fetch(args.poi, city=args.city)
        print(f"✅ ScenicInfo:")
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif args.source == "transport":
        c = TransportCrawler(force_refresh=args.force_refresh)
        result = await c.fetch(f"{args.city}[测试城市]→{args.poi or '测试'}")
        print(f"✅ Transport:")
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif args.source == "weather":
        c = WeatherCrawler(force_refresh=args.force_refresh)
        result = await c.fetch(args.city)
        print(f"✅ Weather:")
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif args.source == "hotel":
        c = HotelCrawler(force_refresh=args.force_refresh)
        result = await c.fetch(args.city)
        print(f"✅ Hotel:")
        print(json.dumps(result, ensure_ascii=False, indent=2))

    elif args.source == "dining":
        c = DiningCrawler(force_refresh=args.force_refresh)
        result = await c.fetch(args.city)
        print(f"✅ Dining:")
        print(json.dumps(result, ensure_ascii=False, indent=2))


if __name__ == "__main__":
    asyncio.run(debug())