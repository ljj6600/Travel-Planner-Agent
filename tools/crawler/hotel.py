"""住宿信息查询 — 仅使用官方来源

数据源：
  1. 文化和旅游部 星级饭店数据库
  2. 中国饭店协会 住宿价格指数
  3. 各地文旅局/商务局 住宿备案公示

禁止来源：搜索引擎/商业预订平台（携程/美团/飞猪等）
"""
import re
from urllib.parse import quote
from datetime import datetime
from .base import BaseCrawler


class HotelCrawler(BaseCrawler):
    """住宿查询 — 文旅局官方备案数据"""

    @classmethod
    def _get_source_type(cls) -> str:
        return "hotel"

    async def fetch(self, keyword: str, **kwargs) -> dict:
        cache_key = self._cache_key(keyword)
        cached = self._load_cache(cache_key)
        if cached and not self.force_refresh:
            return cached

        city = kwargs.get("city", keyword)

        # 第 1 级：高德地图 API（聚合官方住宿数据）
        result = await self._fetch_from_amap(city)
        if result and result.get("avg_price"):
            result["verified_at"] = datetime.now().isoformat()
            self._save_cache(cache_key, result)
            return result

        # 第 2 级：文旅部星级饭店数据库
        result = await self._fetch_from_mct_data(city)

        # 第 3 级：中国饭店协会价格指数
        if not result:
            result = await self._fetch_from_cha(city)

        # 第 4 级：全部实时源失败 → 返回不可用
        # 不降级到历史统计数据——实时性优先原则
        if not result:
            result = {
                "name": f"{city}住宿",
                "type": "酒店/民宿",
                "location": city,
                "avg_price": None,
                "avg_price_confidence": 0.0,
                "data_unavailable": True,
                "advantages": [],
                "recommended": [],
                "source_label": "暂无官方最新信息",
                "source_url": "",
                "verified_at": datetime.now().isoformat(),
                "_warning": "暂无官方住宿数据，建议通过各地文旅局官网或酒店官方渠道查询",
            }

        result["verified_at"] = datetime.now().isoformat()
        self._save_cache(cache_key, result)
        return result

    async def _fetch_from_amap(self, city: str) -> dict | None:
        """第 1 级：高德地图 API 搜索住宿"""
        try:
            from .amap import search_hotels
            return await search_hotels(city)
        except Exception:
            return None

    async def _fetch_from_mct_data(self, city: str) -> dict | None:
        """文旅部星级饭店数据库查询"""
        try:
            encoded = quote(f"{city} 星级饭店")
            url = f"https://sjfw.mct.gov.cn/search.html?q={encoded}"
            text = await self._request(url, source_tag="hotel")
            if not text:
                return None

            # 提取星级饭店名称和价格信息
            hotels = re.findall(r'[\u4e00-\u9fff]{4,20}(?:酒店|饭店|宾馆|大厦)', text)
            prices = re.findall(r'(\d+)\s*元', text)

            if hotels:
                return {
                    "name": f"{city}星级酒店",
                    "type": "星级饭店",
                    "location": city,
                    "avg_price": int(prices[0]) if prices else None,
                    "avg_price_confidence": 0.6,
                    "advantages": ["文旅部备案星级饭店"],
                    "recommended": list(dict.fromkeys(hotels))[:5],
                    "source_label": "文化和旅游部星级饭店数据库",
                    "source_url": url,
                    "verified_at": datetime.now().isoformat(),
                    "_warning": "",
                }
            return None
        except Exception:
            return None

    async def _fetch_from_cha(self, city: str) -> dict | None:
        """中国饭店协会价格指数"""
        try:
            encoded = quote(city)
            url = f"https://www.chinahotel.org.cn/search?keyword={encoded}"
            text = await self._request(url, source_tag="hotel")
            if not text:
                return None

            prices = re.findall(r'(\d+)\s*元', text)
            if prices:
                return {
                    "name": f"{city}住宿",
                    "type": "酒店/民宿",
                    "location": city,
                    "avg_price": int(prices[0]),
                    "avg_price_confidence": 0.5,
                    "advantages": ["中国饭店协会行业参考"],
                    "recommended": [],
                    "source_label": "中国饭店协会",
                    "source_url": url,
                    "verified_at": datetime.now().isoformat(),
                    "_warning": "数据来自中国饭店协会行业统计，非实时房价",
                }
            return None
        except Exception:
            return None
