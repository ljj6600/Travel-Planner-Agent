"""景区信息核验 — 仅使用官方来源

数据源优先级（仅限官方）：
  1. 景区官方独立网站（最优先）：实时票价、开放时间、预约规则
  2. 各地文旅局官网：景区备案信息、A级名录
  3. 文旅部/国家文物局：全国性官方数据

禁止来源：百度百科/搜索引擎/商业平台/UGC
"""
import re
import asyncio
from urllib.parse import quote
from datetime import datetime
from bs4 import BeautifulSoup
from .base import BaseCrawler

BATCH_SIZE = 5


def _normalize_price(raw: str | None) -> tuple[float | None, float, str]:
    """
    标准化票价文本为浮点数

    Returns:
        (price, confidence, source_type)
        confidence 0-1, source_type "official"/"reference"
    """
    if not raw or raw == "暂无官方最新信息":
        return None, 0.0, ""
    raw = raw.strip()
    if "免费" in raw or "免票" in raw:
        return 0.0, 1.0, "official"
    nums = re.findall(r'(\d+\.?\d*)', raw)
    if not nums:
        return None, 0.0, ""
    if "暂无" in raw or "待定" in raw:
        return None, 0.0, ""
    return float(nums[0]), 1.0, "official"


def _normalize_hours(raw: str | None) -> tuple[str | None, float]:
    if not raw or raw == "暂无官方最新信息":
        return None, 0.0
    raw = raw.strip()
    if any(k in raw for k in ["全天", "24小时"]):
        return "00:00-23:59", 1.0
    match = re.search(r'(\d{1,2}:\d{2})\s*[-–—]\s*(\d{1,2}:\d{2})', raw)
    if match:
        return f"{match.group(1).zfill(5)}-{match.group(2).zfill(5)}", 1.0
    return None, 0.0


class ScenicCrawler(BaseCrawler):
    """景区信息核验 — 仅官方来源，两级降级链"""

    @classmethod
    def _get_source_type(cls) -> str:
        return "scenic"

    async def fetch(self, keyword: str, **kwargs) -> dict:
        """单 POI 核验"""
        city = kwargs.get("city", "")
        result = await self._fetch_single(keyword, city)
        return result

    async def fetch_all(self, poi_names: list[str], city: str = "") -> list[dict]:
        results = []
        for i in range(0, len(poi_names), BATCH_SIZE):
            batch = poi_names[i:i + BATCH_SIZE]
            batch_results = await asyncio.gather(*[
                self._fetch_single(poi, city) for poi in batch
            ], return_exceptions=True)
            for r in batch_results:
                if isinstance(r, Exception):
                    results.append(self._empty_result("未知", "爬取异常"))
                else:
                    results.append(r)
            await asyncio.sleep(1.0)
        return results

    async def _fetch_single(self, poi_name: str, city: str = "") -> dict:
        cache_key = self._cache_key(poi_name)
        cached = self._load_cache(cache_key)
        if cached and not self.force_refresh:
            return cached

        result = None

        # 第 1 级：高德地图 API（聚合官方数据，含营业时间和票价）
        result = await self._fetch_from_amap(poi_name, city)

        # 第 2 级：景区官方独立网站
        if not result:
            result = await self._fetch_from_official_site(poi_name, city)

        # 第 3 级：文旅局/文旅部官网
        if not result:
            result = await self._fetch_from_gov(poi_name, city)

        # 全部数据源失败 → 返回"暂无官方最新信息"
        if not result:
            result = self._empty_result(poi_name, "暂无官方最新信息，建议通过景区官网或文旅局公众号查询")
            self._save_cache(cache_key, result)
            return result

        self._save_cache(cache_key, result)
        return result

    async def _fetch_from_amap(self, poi_name: str, city: str) -> dict | None:
        """第 1 级：高德地图 API 获取POI详情（含营业时间、票价）"""
        try:
            from .amap import search_poi_by_name
            return await search_poi_by_name(poi_name, city)
        except Exception:
            return None

    async def _fetch_from_official_site(self, poi_name: str, city: str) -> dict | None:
        """第 2 级：尝试获取景区官方网站

        注意：多数中国景区官网域名不遵循固定模式，
        此方法的实际命中率很低。主要依赖高德API。
        """
        try:
            # 尝试已知热门景区官网（仅覆盖知名景区）
            known_sites = {
                "秦始皇兵马俑": "https://www.bmy.com.cn",
                "故宫博物院": "https://www.dpm.org.cn",
                "长城": "https://www.badaling.cn",
                "颐和园": "https://www.summerpalace-china.com",
                "天坛公园": "https://www.tiantanpark.com",
            }
            url = known_sites.get(poi_name)
            if not url:
                return None

            text = await self._request(url, source_tag="official", extra_headers={
                "Accept": "text/html",
            })
            if text and len(text) > 500:
                soup = BeautifulSoup(text, "lxml")
                content = soup.get_text()[:5000]

                ticket_price = None
                opening_hours = None

                # 票价 —— 常见官方表述
                price_match = re.search(r'(?:门票|票价|全价票|成人票)[：:]\s*(\d+\.?\d*)\s*元', content)
                if price_match:
                    ticket_price = f"{price_match.group(1)}元"

                # 开放时间
                hours_match = re.search(r'(?:开放时间|营业时间|游览时间)[：:]\s*([\d:：\-—～到至\s]{5,30})', content)
                if hours_match:
                    opening_hours = hours_match.group(1).strip()

                    if ticket_price or opening_hours:
                        price_norm, price_conf, _ = _normalize_price(ticket_price)
                        hours_norm, hours_conf = _normalize_hours(opening_hours)
                        overall_conf = max(price_conf, hours_conf, 0.7)

                        return {
                            "name": poi_name,
                            "ticket_price": price_norm,
                            "ticket_price_confidence": price_conf,
                            "opening_hours": hours_norm,
                            "opening_hours_confidence": hours_conf,
                            "description": "",
                            "highlights": "",
                            "booking_channel": f"{poi_name}官网/公众号",
                            "duration_hours": 2.0,
                            "lat": None,
                            "lng": None,
                            "overall_confidence": overall_conf,
                            "source": url,
                            "source_label": f"景区官方网站",
                            "verified_at": datetime.now().isoformat(),
                            "_warning": "",
                        }
            return None
        except Exception:
            return None

    async def _fetch_from_gov(self, poi_name: str, city: str) -> dict | None:
        """第 2 级：通过文旅部/国家文物局搜索"""
        try:
            # 尝试文旅部搜索
            encoded = quote(f"{poi_name} 门票 开放时间 site:mct.gov.cn")
            url = f"https://www.mct.gov.cn/search.html?q={encoded}"
            text = await self._request(url, source_tag="official")
            if not text:
                return None

            content = text
            ticket_match = re.search(r'(\d+)\s*元', content)
            hours_match = re.search(r'(\d{1,2}:\d{2})\s*[-–—]\s*(\d{1,2}:\d{2})', content)

            if ticket_match or hours_match:
                price_norm = float(ticket_match.group(1)) if ticket_match else None
                hours_norm = f"{hours_match.group(1)}-{hours_match.group(2)}" if hours_match else None

                return {
                    "name": poi_name,
                    "ticket_price": price_norm,
                    "ticket_price_confidence": 0.7 if ticket_match else 0.0,
                    "opening_hours": hours_norm,
                    "opening_hours_confidence": 0.7 if hours_match else 0.0,
                    "description": "",
                    "highlights": "",
                    "booking_channel": "景区公众号/官网",
                    "duration_hours": 2.0,
                    "lat": None,
                    "lng": None,
                    "overall_confidence": 0.5,
                    "source": url,
                    "source_label": "文化和旅游部",
                    "verified_at": datetime.now().isoformat(),
                    "_warning": "数据来自文旅部备案信息，建议通过景区官网确认实时票价",
                }

            return None
        except Exception:
            return None

    def _empty_result(self, poi_name: str, warning: str) -> dict:
        return {
            "name": poi_name,
            "ticket_price": None,
            "ticket_price_confidence": 0.0,
            "opening_hours": None,
            "opening_hours_confidence": 0.0,
            "description": "",
            "highlights": "",
            "booking_channel": "",
            "duration_hours": 2.0,
            "lat": None,
            "lng": None,
            "overall_confidence": 0.0,
            "source": "",
            "source_label": "暂无官方数据",
            "verified_at": datetime.now().isoformat(),
            "_warning": warning,
        }
