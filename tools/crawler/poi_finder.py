"""POI 发现器：通过各地文旅局官网发现目的地热门景点

数据来源：各地市文化和旅游局官方网站
禁止来源：马蜂窝/百度百科/搜索引擎等非官方来源
"""
import re
import asyncio
from urllib.parse import quote
from bs4 import BeautifulSoup
from .base import BaseCrawler


# 各地文旅局 URL 模板（已知城市）
_CITY_OFFICIAL_SITES = {
    "北京": "https://whlyj.beijing.gov.cn",
    "上海": "https://whlyj.sh.gov.cn",
    "广州": "https://wglj.gz.gov.cn",
    "深圳": "https://wglj.sz.gov.cn",
    "成都": "https://cdwglj.chengdu.gov.cn",
    "杭州": "https://wgly.hangzhou.gov.cn",
    "西安": "https://wgly.xa.gov.cn",
    "重庆": "https://whlyw.cq.gov.cn",
    "武汉": "https://wglj.wuhan.gov.cn",
    "长沙": "https://wglj.changsha.gov.cn",
    "南京": "https://wglj.nanjing.gov.cn",
    "苏州": "https://wglj.suzhou.gov.cn",
    "昆明": "https://whlyj.km.gov.cn",
    "大理": "https://wglj.dali.gov.cn",
    "丽江": "https://wglj.lijiang.gov.cn",
    "厦门": "https://wglj.xm.gov.cn",
    "青岛": "https://whlyj.qingdao.gov.cn",
    "大连": "https://wglj.dl.gov.cn",
    "三亚": "https://wglj.sanya.gov.cn",
    "哈尔滨": "https://whlyj.harbin.gov.cn",
    "南昌": "https://wglj.nc.gov.cn",
}


class PoiFinder(BaseCrawler):
    """实时 POI 发现：各地文旅局官网 → 官方景区名录"""

    @classmethod
    def _get_source_type(cls) -> str:
        return "poi_finder"

    async def fetch(self, keyword: str, **kwargs) -> dict:
        """兼容基类接口"""
        pois = await self.fetch_poi_list(keyword)
        return {"city": keyword, "pois": pois}

    async def fetch_poi_list(self, city: str, max_pois: int = 15) -> list[str]:
        """
        发现目的地热门景点（多层数据源：高德API→文旅局→文旅部）

        Args:
            city: 城市名
            max_pois: 最多返回 POI 数量

        Returns:
            纯 POI 名称列表（已去重）
        """
        cache_key = self._cache_key(city)
        cached = self._load_cache(cache_key)
        if cached and not self.force_refresh:
            return cached["pois"][:max_pois]

        # 第 1 级：高德地图 API（最可靠，无反爬问题）
        pois = await self._fetch_from_amap(city)

        # 第 2 级：各地文旅局官网
        if len(pois) < 3:
            pois = await self._fetch_from_local_gov(city)

        # 第 3 级：文旅部官网搜索
        if len(pois) < 3:
            pois = await self._fetch_from_mct_search(city)

        self._save_cache(cache_key, {"pois": pois, "city": city, "source": "高德地图/文旅局"})
        return pois[:max_pois]

    async def _fetch_from_amap(self, city: str) -> list[str]:
        """第 1 级：高德地图 API 搜索景点"""
        try:
            from .amap import search_poi_list
            pois_data = await search_poi_list(city, types="风景名胜", max_count=15)
            return [p["name"] for p in pois_data if p.get("name")]
        except Exception:
            return []

    async def _fetch_from_local_gov(self, city: str) -> list[str]:
        """从各地文旅局官网获取景区列表"""
        base_url = _CITY_OFFICIAL_SITES.get(city)
        if not base_url:
            return []

        pois = []

        # 尝试多个常见景区列表路径
        paths = [
            "/jd/", "/jingqu/", "/lyjd/",
            "/list.html?cate=scenic", "/scenic/list.html",
        ]
        for path in paths:
            url = f"{base_url}{path}"
            try:
                text = await self._request(url, source_tag="official")
            except Exception:
                continue
            if not text:
                continue

            soup = BeautifulSoup(text, "lxml")
            content = soup.get_text()

            # 提取景区名称（中文 2-10 字 + 景区/公园/博物馆等后缀）
            pattern = r'[\u4e00-\u9fff]{2,10}(?:景区|公园|博物馆|遗址|山|塔|寺|庙|楼|街|城|园|馆|宫|陵|谷|洞|湖|海|岛|湾|泉|瀑|林|庄|寨|堡|廊|桥|阁)'
            found = re.findall(pattern, content)
            for name in found:
                name = name.strip()
                if name and len(name) >= 2 and name not in pois:
                    pois.append(name)

            if pois:
                break

        return pois[:20]

    async def _fetch_from_mct_search(self, city: str) -> list[str]:
        """从文旅部官网搜索城市景区"""
        try:
            encoded = quote(f"{city} A级景区")
            url = f"https://www.mct.gov.cn/search.html?q={encoded}"
            text = await self._request(url, source_tag="official")
            if not text:
                return []

            soup = BeautifulSoup(text, "lxml")
            pois = []
            pattern = r'[\u4e00-\u9fff]{2,10}(?:景区|公园|博物馆|遗址|山)'
            found = re.findall(pattern, soup.get_text())
            for name in found:
                name = name.strip()
                if name and name not in pois and city[:1] in name:
                    pois.append(name)
            return pois[:10]

        except Exception:
            return []
