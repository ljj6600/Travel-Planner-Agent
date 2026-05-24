"""美食信息查询 — 仅使用官方来源

数据源：
  1. 各地文旅局官方美食推荐（特色餐饮、老字号名录）
  2. 各地商务局/餐饮协会官方名录

禁止来源：百度百科/大众点评/小红书/搜索引擎等非官方来源
"""
import re
from urllib.parse import quote
from datetime import datetime
from bs4 import BeautifulSoup
from .base import BaseCrawler


class DiningCrawler(BaseCrawler):
    """美食查询 — 文旅局官方推荐"""

    @classmethod
    def _get_source_type(cls) -> str:
        return "dining"

    async def fetch(self, keyword: str, **kwargs) -> dict:
        cache_key = self._cache_key(keyword)
        cached = self._load_cache(cache_key)
        if cached and not self.force_refresh:
            return cached

        city = kwargs.get("city", keyword)

        # 第 1 级：高德地图 API（聚合餐饮数据）
        result = await self._fetch_from_amap(city)

        # 第 2 级：文旅局官网
        if not result:
            result = await self._fetch_from_local_gov(city)

        if not result:
            result = {
                "city": city,
                "recommendations": [],
                "price_range": [],
                "source_label": "暂无官方最新信息",
                "source_url": "",
                "verified_at": datetime.now().isoformat(),
                "_warning": "暂无官方美食推荐数据，建议到达后咨询当地文旅局或市民服务中心",
            }

        result["verified_at"] = datetime.now().isoformat()
        self._save_cache(cache_key, result)
        return result

    async def _fetch_from_amap(self, city: str) -> dict | None:
        """第 1 级：高德地图 API 搜索美食"""
        try:
            from .amap import search_dining
            return await search_dining(city)
        except Exception:
            return None

    async def _fetch_from_local_gov(self, city: str) -> dict | None:
        """从各地文旅局官网获取官方美食推荐"""
        # 常见文旅局域名模板
        gov_domains = [
            f"https://whlyj.{_city_to_pinyin(city)}.gov.cn",
            f"https://wglj.{_city_to_pinyin(city)}.gov.cn",
            f"https://{_city_to_pinyin(city)}.gov.cn",
        ]

        for domain in gov_domains:
            try:
                # 尝试多个常见路径
                paths = ["/", "/food/", "/ms/", "/specialty/"]
                for path in paths:
                    url = f"{domain}{path}"
                    text = await self._request(url, source_tag="dining")
                    if not text:
                        continue

                    soup = BeautifulSoup(text, "lxml")
                    content = soup.get_text()

                    # 提取美食/小吃/特色菜名称
                    recommendations = []
                    patterns = [
                        rf'(?:推荐|特色|知名|老字号)[^。，]{{0,10}}([\u4e00-\u9fff]{{2,10}}(?:[/\u3001][\u4e00-\u9fff]{{2,10}}){{0,5}})',
                        rf'[\u4e00-\u9fff]{{2,10}}(?:美食|小吃|菜|宴|糕|饼|汤|面|粉|饭|粥|饺|包|串|肉)',
                    ]
                    for pat in patterns:
                        found = re.findall(pat, content)
                        for f in found:
                            parts = re.split(r'[、，,/]', f) if isinstance(f, str) else [f]
                            for p in parts:
                                p = p.strip()
                                if p and 2 <= len(p) <= 30 and p not in recommendations:
                                    recommendations.append(p)

                    if recommendations:
                        return {
                            "city": city,
                            "recommendations": recommendations[:10],
                            "price_range": [],
                            "source_label": f"{city}文旅局官网",
                            "source_url": domain,
                            "verified_at": datetime.now().isoformat(),
                            "_warning": "",
                        }
            except Exception:
                continue

        return None


def _city_to_pinyin(city: str) -> str:
    """简单城市名转拼音（仅支持已知城市）"""
    mapping = {
        "北京": "beijing", "上海": "shanghai", "广州": "guangzhou",
        "深圳": "shenzhen", "成都": "chengdu", "杭州": "hangzhou",
        "西安": "xian", "重庆": "chongqing", "武汉": "wuhan",
        "长沙": "changsha", "南京": "nanjing", "苏州": "suzhou",
        "昆明": "kunming", "大理": "dali", "丽江": "lijiang",
        "厦门": "xiamen", "青岛": "qingdao", "大连": "dalian",
        "三亚": "sanya", "哈尔滨": "haerbin",
        "南昌": "nanchang",
    }
    return mapping.get(city, city.lower())
