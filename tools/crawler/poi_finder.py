"""POI 发现器：运行时搜索目的地热门景点清单（纯名称，无业务数据）"""
import re
import asyncio
from urllib.parse import quote
from bs4 import BeautifulSoup
from .base import BaseCrawler


class PoiFinder(BaseCrawler):
    """实时 POI 发现：马蜂窝 → 百度百科 → 搜索引擎"""

    @classmethod
    def _get_source_type(cls) -> str:
        return "poi_finder"

    async def fetch(self, keyword: str, **kwargs) -> dict:
        """兼容基类接口"""
        return {"city": keyword, "pois": await self.fetch_poi_list(keyword)}

    async def fetch_poi_list(self, city: str, max_pois: int = 15) -> list[str]:
        """
        实时搜索目的地热门 POI 名称列表

        Args:
            city: 城市名
            max_pois: 最多返回 POI 数量

        Returns:
            纯 POI 名称列表（按热门程度排序）
        """
        cache_key = self._cache_key(city)
        cached = self._load_cache(cache_key)
        if cached and not self.force_refresh:
            return cached["pois"][:max_pois]

        # 第 1 级：马蜂窝目的地页
        pois = await self._fetch_from_mafengwo(city)

        # 第 2 级：百度百科
        if len(pois) < 3:
            pois = await self._fetch_from_baike(city)

        # 第 3 级（终极兜底）：通用搜索
        if len(pois) < 3:
            pois = await self._fetch_from_search(city)

        # 过滤明显不是POI的项（章节标题、历史时期等）
        pois = self._filter_pois(pois)

        self._save_cache(cache_key, {"pois": pois, "city": city})
        return pois[:max_pois]

    def _filter_pois(self, pois: list[str]) -> list[str]:
        """过滤掉明显不是景点的文本（百科章节标题、历史时期等）"""
        # 排除的关键词模式
        exclude_patterns = [
            r'^▪',              # 百科章节标记
            r'名称衍变', r'历史沿革', r'行政区划',  # 百科通用章节
            r'^(远古|先秦|两汉|魏晋|隋唐|两宋|元代|明代|清代|民国|新中国)',
            r'^(旧石器|新石器|夏商|西周|春秋|战国|秦汉|三国|南北朝|五代)',
            r'地理环境', r'人口', r'政治', r'经济', r'文化', r'社会',
            r'交通', r'教育', r'科技', r'卫生', r'体育',
        ]
        result = []
        for p in pois:
            excluded = False
            for pat in exclude_patterns:
                if re.search(pat, p):
                    excluded = True
                    break
            if not excluded and p not in result:
                result.append(p)
        return result

    async def _fetch_from_mafengwo(self, city: str) -> list[str]:
        """马蜂窝搜索页 → 提取景点名"""
        try:
            encoded = quote(f"{city}景点")
            url = f"https://www.mafengwo.cn/search/q.php?q={encoded}"
            text = await self._request(url, source_tag="mafengwo")
            if not text:
                return []

            soup = BeautifulSoup(text, "lxml")
            pois = []

            # 尝试多个选择器匹配马蜂窝搜索结果
            for selector in [
                "div._j_srch_list span.title",
                "div.result-list .item .title",
                "div.scenic-list .title a",
                "a._j_poi_title",
            ]:
                elements = soup.select(selector)
                if elements:
                    for el in elements:
                        name = el.get_text(strip=True)
                        if name and len(name) <= 30:
                            pois.append(name)
                    break

            # 去重
            seen = set()
            unique = []
            for p in pois:
                if p not in seen:
                    seen.add(p)
                    unique.append(p)
            return unique[:20]

        except Exception as e:
            import logging
            logging.getLogger("engine.crawler").warning(f"马蜂窝查询失败 {city}: {e}")
            return []

    async def _fetch_from_baike(self, city: str) -> list[str]:
        """百度百科「主要景点」章节"""
        try:
            encoded = quote(city)
            url = f"https://baike.baidu.com/item/{encoded}"
            text = await self._request(url, source_tag="baike")
            if not text:
                return []

            soup = BeautifulSoup(text, "lxml")
            pois = []

            # 严格匹配「主要景点」「风景区」「旅游景点」等确定章节
            section_titles = ["主要景点", "风景区", "旅游景点", "著名景点", "名胜古迹"]
            for title_text in section_titles:
                for heading in soup.find_all(["h2", "h3", "dt"]):
                    if heading.get_text(strip=True) == title_text or \
                       heading.get_text(strip=True).startswith(title_text):
                        # 找下一个 ul/ol/dl/div.para
                        ul = heading.find_next(["ul", "ol", "dl"])
                        if ul:
                            for li in ul.find_all(["li", "dd"]):
                                name = li.get_text(strip=True)
                                # 过滤掉括号内说明
                                name = re.split(r'[（(]', name)[0].strip()
                                name = re.sub(r'^\d+[\.\、\s]*', '', name)
                                if name and 2 <= len(name) <= 30:
                                    pois.append(name)
                        break

            if pois:
                return pois[:20]

            # 备选：从 infobox 提取「景点级别」相关标签
            for label in ["景点级别", "景点", "推荐景点"]:
                for dt in soup.find_all("dt", class_="basicInfo-item"):
                    if label in dt.get_text(strip=True):
                        dd = dt.find_next("dd", class_="basicInfo-item")
                        if dd:
                            text_val = dd.get_text(strip=True)
                            # 从文本中提取景点名
                            names = re.findall(r'[\u4e00-\u9fff]{2,10}(?:景区|公园|博物馆|遗址|山|塔|寺|庙|楼|街|城|园)',
                                               text_val)
                            pois.extend(names)
                        break

            return pois[:20]

        except Exception as e:
            import logging
            logging.getLogger("engine.crawler").warning(f"百科查询失败 {city}: {e}")
            return []

    async def _fetch_from_search(self, city: str) -> list[str]:
        """搜索引擎兜底：提取搜索片段中的景点名"""
        try:
            # 使用多个查询词提高命中率
            queries = [
                f"{city} 必去景点 排名",
                f"{city} 热门景点推荐",
            ]
            all_pois = []
            for q in queries:
                encoded = quote(q)
                url = f"https://www.bing.com/search?q={encoded}"
                text = await self._request(url, source_tag="search")
                if not text:
                    continue

                soup = BeautifulSoup(text, "lxml")
                content = soup.get_text()

                # 模式1：XX景点/景区/旅游区
                pattern1 = r'[\u4e00-\u9fff]{2,8}(?:[·•][\u4e00-\u9fff]{2,8})*(?=景点|门票|景区|旅游区)'
                matches = re.findall(pattern1, content)
                for m in matches:
                    m = m.strip()
                    if m and m not in all_pois:
                        all_pois.append(m)

                # 模式2：从搜索结果标题提取 (如 "重庆洪崖洞旅游攻略")
                for result in soup.select("li.b_algo h2 a, .b_algo h2 a"):
                    title = result.get_text(strip=True)
                    # 提取城市后的景点名
                    found = re.findall(rf'{re.escape(city)}[^，。！]*?([\u4e00-\u9fff]{{2,10}})', title)
                    for f in found:
                        if f not in all_pois and f != city:
                            all_pois.append(f)

                # 模式3：搜索结果摘要中的常见景点格式
                for snippet in soup.select(".b_caption p, .b_snippet"):
                    text_s = snippet.get_text(strip=True)
                    found = re.findall(r'(?:推荐|打卡|必去)[：:]\s*([^。，]{2,60})', text_s)
                    for f in found:
                        parts = re.split(r'[、，,/]', f)
                        for part in parts:
                            part = part.strip()
                            if part and 2 <= len(part) <= 25 and part not in all_pois:
                                all_pois.append(part)

            return list(dict.fromkeys(all_pois))[:20]

        except Exception as e:
            import logging
            logging.getLogger("engine.crawler").warning(f"搜索引擎兜底失败 {city}: {e}")
            return []