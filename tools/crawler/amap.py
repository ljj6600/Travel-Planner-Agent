"""高德地图 API 爬虫 — 官方渠道聚合数据

替代方案：当直连官方源（文旅局/景区官网）不可用时，
使用高德地图开放 API 获取结构化数据。

来源说明：高德地图的数据来源于文旅局、景区、12306 等官方渠道聚合，
虽非一手官方源，但比搜索引擎/百科/商业平台更可靠。
"""
import os
import json
import logging
from datetime import datetime
from urllib.parse import quote

import httpx

logger = logging.getLogger("tools.crawler.amap")

# API Key 读取优先级：环境变量 > config.yaml > 无
_amap_key = None


def _get_amap_key() -> str | None:
    """获取高德 API Key（不硬编码在代码中）"""
    global _amap_key
    if _amap_key:
        return _amap_key

    # 1) 环境变量
    key = os.environ.get("AMAP_KEY")
    if key:
        _amap_key = key
        return key

    # 2) config.yaml（.gitignore 中排除）
    logger.warning("AMAP_KEY 未配置！请设置环境变量 AMAP_KEY 或创建 config.yaml")
    logger.warning("高德API不可用，将降级到官方直连爬虫（文旅局/景区官网）")
    try:
        import yaml
        config_paths = [
            os.path.join(os.path.dirname(__file__), "..", "..", "config.yaml"),
            os.path.join(os.path.dirname(__file__), "..", "..", "..", "config.yaml"),
        ]
        for cp in config_paths:
            if os.path.exists(cp):
                with open(cp, "r") as f:
                    cfg = yaml.safe_load(f)
                    key = cfg.get("amap_key", "")
                    if key:
                        _amap_key = key
                        return key
    except Exception:
        pass

    return None


# 高德 POI 分类编码
AMAP_TYPES = {
    "scenic": "风景名胜",        # 景点/景区
    "hotel": "住宿服务",         # 酒店/宾馆
    "dining": "餐饮服务",        # 餐厅/美食
    "museum": "博物馆",          # 博物馆
}

# 请求超时
TIMEOUT = 10
MAX_RETRY = 2


async def _amap_request(params: dict) -> dict | None:
    """统一高德 API 请求"""
    key = _get_amap_key()
    if not key:
        logger.warning("AMAP_KEY 未配置，请设置环境变量或 config.yaml")
        return None

    params["key"] = key
    url = "https://restapi.amap.com/v3/place/text"

    for attempt in range(MAX_RETRY + 1):
        try:
            async with httpx.AsyncClient(timeout=TIMEOUT) as client:
                resp = await client.get(url, params=params)
                data = resp.json()
                if data.get("status") == "1" and int(data.get("count", 0)) > 0:
                    return data
                return None
        except Exception as e:
            logger.warning(f"高德API请求失败 (attempt {attempt+1}): {e}")
            if attempt < MAX_RETRY:
                import asyncio
                await asyncio.sleep(1)
            else:
                return None


async def search_poi_list(city: str, types: str = "风景名胜", max_count: int = 15) -> list[dict]:
    """搜索城市的POI列表（景点/酒店/餐饮）

    Args:
        city: 城市名
        types: POI类型（风景名胜/住宿服务/餐饮服务）
        max_count: 最大返回数量

    Returns:
        [{"name": str, "location": "lng,lat", "address": str,
          "tel": str, "type": str, "typecode": str,
          "opening_hours": str, "ticket_price": str}, ...]
    """
    params = {
        "keywords": "",
        "types": types,
        "city": city,
        "offset": min(max_count, 25),
        "page": 1,
        "extensions": "all",
    }

    data = await _amap_request(params)
    if not data:
        return []

    pois = []
    for p in data.get("pois", []):
        biz_ext = p.get("biz_ext", {}) or {}
        poi = {
            "name": p.get("name", ""),
            "location": p.get("location", ""),  # "lng,lat"
            "address": p.get("address", ""),
            "tel": p.get("tel", ""),
            "type": p.get("type", ""),
            "typecode": p.get("typecode", ""),
            "opening_hours": biz_ext.get("opentime", ""),
            "ticket_price": biz_ext.get("ticket_price", ""),
            "website": p.get("website", ""),
            "source": "高德地图（聚合官方数据）",
        }
        pois.append(poi)

    return pois


async def search_poi_by_name(name: str, city: str = "") -> dict | None:
    """按名称搜索单个POI详情（含营业时间、票价）

    Returns:
        {name, location, address, opening_hours, ticket_price, tel, ...}
    """
    params = {
        "keywords": name,
        "types": "风景名胜",
        "city": city if city else "",
        "offset": 5,
        "page": 1,
        "extensions": "all",
    }

    data = await _amap_request(params)
    if not data:
        return None

    for p in data.get("pois", []):
        p_name = p.get("name", "")
        if name in p_name or p_name in name:
            biz_ext = p.get("biz_ext", {}) or {}
            location = p.get("location", "")
            lat, lng = None, None
            if location and "," in location:
                parts = location.split(",")
                if len(parts) == 2:
                    try:
                        lng, lat = float(parts[0]), float(parts[1])
                    except ValueError:
                        pass

            return {
                "name": p_name,
                "ticket_price": biz_ext.get("ticket_price", ""),
                "opening_hours": biz_ext.get("opentime", ""),
                "ticket_price_confidence": 0.7 if biz_ext.get("ticket_price") else 0.0,
                "opening_hours_confidence": 0.7 if biz_ext.get("opentime") else 0.0,
                "lat": lat,
                "lng": lng,
                "address": p.get("address", ""),
                "tel": p.get("tel", ""),
                "type": p.get("type", ""),
                "overall_confidence": 0.7,
                "source_label": "高德地图（聚合官方数据）",
                "verified_at": datetime.now().isoformat(),
                "_warning": "",
            }

    return None


async def search_hotels(city: str) -> dict | None:
    """搜索城市住宿"""
    pois = await search_poi_list(city, types="住宿服务", max_count=10)
    if not pois:
        return None

    prices = []
    for p in pois:
        price_str = p.get("ticket_price", "")
        if price_str:
            try:
                prices.append(int(price_str))
            except ValueError:
                pass

    return {
        "name": f"{city}热门住宿",
        "type": "酒店/民宿",
        "location": city,
        "avg_price": round(sum(prices) / len(prices)) if prices else None,
        "avg_price_confidence": 0.6 if prices else 0.0,
        "advantages": ["高德地图聚合数据"],
        "recommended": [p["name"] for p in pois[:5]],
        "source_label": "高德地图（聚合官方数据）",
        "verified_at": datetime.now().isoformat(),
        "_warning": "",
    }


async def search_dining(city: str) -> dict | None:
    """搜索城市美食"""
    pois = await search_poi_list(city, types="餐饮服务", max_count=15)
    if not pois:
        return None

    return {
        "city": city,
        "recommendations": [p["name"] for p in pois[:10]],
        "price_range": [],
        "source_label": "高德地图（聚合官方数据）",
        "verified_at": datetime.now().isoformat(),
        "_warning": "",
    }
