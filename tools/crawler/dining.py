"""美食信息实时查询 — 百度百科 → 搜索引擎"""
import re
from urllib.parse import quote
from datetime import datetime
from bs4 import BeautifulSoup
from .base import BaseCrawler


class DiningCrawler(BaseCrawler):
    """实时美食推荐查询"""

    @classmethod
    def _get_source_type(cls) -> str:
        return "dining"

    async def fetch(self, keyword: str, **kwargs) -> dict:
        cache_key = self._cache_key(keyword)
        cached = self._load_cache(cache_key)
        if cached and not self.force_refresh:
            return cached

        result = await self._fetch_from_baike(keyword)

        if not result or not result.get("recommendations"):
            result = await self._fetch_from_search(keyword)

        if not result:
            result = {
                "city": keyword,
                "recommendations": [],
                "price_range": [],
                "source_label": "无数据",
                "source_url": "",
                "verified_at": datetime.now().isoformat(),
                "_warning": "美食数据暂未获取到",
            }

        result["verified_at"] = datetime.now().isoformat()
        self._save_cache(cache_key, result)
        return result

    async def _fetch_from_baike(self, city: str) -> dict | None:
        """百度百科「XX美食」词条"""
        try:
            keywords = [f"{city}美食", f"{city}菜", f"{city}饮食"]
            for kw in keywords:
                encoded = quote(kw)
                url = f"https://baike.baidu.com/item/{encoded}"
                text = await self._request(url, source_tag="baike")
                if not text:
                    continue

                soup = BeautifulSoup(text, "lxml")
                recommendations = []
                for dt in soup.find_all(["dt", "h3", "h4"]):
                    if any(k in dt.get_text(strip=True) for k in
                           ["代表菜", "特色菜", "名菜", "特色美食", "推荐"]):
                        dd = dt.find_next(["dd", "ul", "ol", "div"])
                        if dd:
                            for item in dd.find_all(["li", "dd", "p"]):
                                text_item = item.get_text(strip=True)
                                if text_item and 2 <= len(text_item) <= 80:
                                    recommendations.append(text_item)

                if recommendations:
                    return {
                        "city": city,
                        "recommendations": recommendations[:10],
                        "price_range": [],
                        "source_label": "百度百科",
                        "source_url": url,
                        "verified_at": datetime.now().isoformat(),
                        "_warning": "",
                    }

            return None

        except Exception:
            return None

    async def _fetch_from_search(self, city: str) -> dict | None:
        """搜索引擎查询美食推荐"""
        try:
            encoded = quote(f"{city} 特色美食推荐")
            url = f"https://www.bing.com/search?q={encoded}"
            text = await self._request(url, source_tag="search")
            if not text:
                return None

            soup = BeautifulSoup(text, "lxml")
            content = soup.get_text()
            recommendations = []

            patterns = [
                rf'{city}[^。，]*?(?:美食|小吃|特色菜)[^。，]*?[：:]\s*([^。，]{{2,60}})',
                r'(?:推荐|必吃|招牌|特色)[^。，]{{0,10}}([\u4e00-\u9fff]{{2,10}}(?:[/\u3001][\u4e00-\u9fff]{{2,10}}){{0,5}})',
            ]
            for pat in patterns:
                found = re.findall(pat, content)
                for f in found:
                    parts = re.split(r'[、，,/]', f)
                    for p in parts:
                        p = p.strip()
                        if p and 2 <= len(p) <= 30 and p not in recommendations:
                            recommendations.append(p)

            for result in soup.select("li.b_algo h2 a, .b_algo h2 a"):
                title = result.get_text(strip=True)
                if city in title and ("美食" in title or "小吃" in title or "吃" in title):
                    recommendations.append(title[:50])

            if recommendations:
                return {
                    "city": city,
                    "recommendations": recommendations[:10],
                    "price_range": [],
                    "source_label": "搜索引擎",
                    "source_url": url,
                    "verified_at": datetime.now().isoformat(),
                    "_warning": "美食推荐源自网络搜索，仅供参考",
                }
            return None

        except Exception:
            return None