"""住宿信息实时查询 — 搜索引擎"""
import re
from urllib.parse import quote
from datetime import datetime
from .base import BaseCrawler


class HotelCrawler(BaseCrawler):
    """实时住宿推荐查询"""

    @classmethod
    def _get_source_type(cls) -> str:
        return "hotel"

    async def fetch(self, keyword: str, **kwargs) -> dict:
        cache_key = self._cache_key(keyword)
        cached = self._load_cache(cache_key)
        if cached and not self.force_refresh:
            return cached

        city = kwargs.get("city", keyword)
        result = await self._fetch_from_search(city)

        if not result:
            result = self._default_result(city)

        result["verified_at"] = datetime.now().isoformat()
        self._save_cache(cache_key, result)
        return result

    async def _fetch_from_search(self, city: str) -> dict | None:
        try:
            # 多查询词提高命中率
            queries = [
                f"{city} 酒店价格 多少钱一晚",
                f"{city} 住宿推荐 均价",
            ]
            all_prices = []
            all_hotels = []

            for q in queries:
                encoded = quote(q)
                url = f"https://www.bing.com/search?q={encoded}"
                text = await self._request(url, source_tag="search")
                if not text:
                    continue

                from bs4 import BeautifulSoup
                soup = BeautifulSoup(text, "lxml")

                # 提取价格信息
                prices = re.findall(r'(\d+)\s*[-–—~至]\s*(\d+)\s*元', text)
                single_price = re.findall(r'(\d+)\s*元\s*/?\s*[晚间]', text)

                for p in prices:
                    all_prices.extend([int(p[0]), int(p[1])])
                for p in single_price:
                    all_prices.append(int(p))

                # 提取酒店名称
                for result in soup.select("li.b_algo h2 a, .b_algo h2 a"):
                    title = result.get_text(strip=True)
                    if any(k in title for k in ["酒店", "宾馆", "民宿", "公寓"]):
                        all_hotels.append(title[:30])

            price_range = []
            if all_prices:
                price_range = [min(all_prices), max(all_prices)]

            avg_price = round(sum(price_range) / len(price_range)) if price_range else None
            confidence = 0.4 if avg_price else 0.0

            advantages = []
            if avg_price:
                if avg_price < 200:
                    advantages.append("经济实惠")
                elif avg_price < 400:
                    advantages.append("性价比之选")
                elif avg_price < 800:
                    advantages.append("舒适品质")
                else:
                    advantages.append("高端奢华")
                advantages.append(f"{city}核心住宿区域")

            return {
                "name": f"{city}热门住宿",
                "type": "酒店/民宿",
                "location": city,
                "avg_price": avg_price,
                "avg_price_confidence": confidence,
                "advantages": advantages[:3],
                "recommended": list(dict.fromkeys(all_hotels))[:5],
                "source_label": f"搜索引擎(估算)",
                "source_url": url,
                "verified_at": datetime.now().isoformat(),
                "_warning": "住宿价格为搜索引擎估算，建议通过携程/美团确认" if confidence < 0.5 else "",
            }

        except Exception:
            return None

    def _default_result(self, city: str) -> dict:
        """根据城市给出合理默认值"""
        # 城市分档均价（元/晚）
        CITY_PRICE_TIERS = {
            "北京": 400, "上海": 400, "广州": 350, "深圳": 350,
            "成都": 300, "重庆": 280, "杭州": 350, "西安": 280,
            "武汉": 280, "长沙": 260, "南京": 300, "苏州": 300,
            "昆明": 250, "大理": 280, "丽江": 250, "厦门": 350,
            "青岛": 300, "大连": 280, "三亚": 400, "哈尔滨": 250,
        }
        avg = CITY_PRICE_TIERS.get(city, 250)
        return {
            "name": f"{city}住宿",
            "type": "酒店/民宿",
            "location": city,
            "avg_price": avg,
            "avg_price_confidence": 0.3,
            "advantages": [f"{city}核心住宿区域"],
            "recommended": [],
            "source_label": "估算（搜索暂未获取到实时数据）",
            "source_url": "",
            "verified_at": datetime.now().isoformat(),
            "_warning": "住宿价格为通用估算，建议通过携程/美团查看实时价格",
        }