"""景区信息实时核验 — 三级降级链 + 数据标准化 + 分批处理"""
import re
import asyncio
from urllib.parse import quote
from datetime import datetime
from bs4 import BeautifulSoup
from .base import BaseCrawler

BATCH_SIZE = 5


def _normalize_price(raw: str | None) -> tuple[float | None, float]:
    """
    标准化票价文本为浮点数

    Returns:
        (price, confidence)  confidence 0-1
    """
    if not raw or raw == "待官方核验":
        return None, 0.0
    raw = raw.strip()
    if "免费" in raw or "免票" in raw:
        return 0.0, 0.9
    nums = re.findall(r'(\d+\.?\d*)', raw)
    if not nums:
        return None, 0.0
    if "暂无" in raw or "待定" in raw:
        return None, 0.0
    # 区间价取下限
    if "-" in raw or "~" in raw or "起" in raw:
        return float(nums[0]), 0.6
    return float(nums[0]), 0.8


def _normalize_hours(raw: str | None) -> tuple[str | None, float]:
    """
    标准化开放时间为 HH:MM-HH:MM 格式

    Returns:
        (hours_str, confidence)
    """
    if not raw or raw == "待官方核验":
        return None, 0.0

    raw = raw.strip()

    # 全天开放
    if any(k in raw for k in ["全天", "24小时", "全天候"]):
        return "00:00-23:59", 0.6

    # 已标准格式 "08:30-17:00"
    match = re.search(r'(\d{1,2}:\d{2})\s*[-–—]\s*(\d{1,2}:\d{2})', raw)
    if match:
        start = match.group(1).zfill(5)
        end = match.group(2).zfill(5)
        return f"{start}-{end}", 0.9

    # 中文时间 "早8:30到晚5点"
    match = re.search(
        r'(?:早|早上|上午)?(\d{1,2})[点时:：](\d{0,2})\s*(?:到|至)\s*'
        r'(?:下?午|晚上?|晚间?)?(\d{1,2})[点时:：](\d{0,2})',
        raw,
    )
    if match:
        start_h, start_m, end_h, end_m = match.groups()
        start_m = start_m or "00"
        end_m = end_m or "00"
        return f"{int(start_h):02d}:{start_m.zfill(2)}-{int(end_h):02d}:{end_m.zfill(2)}", 0.6

    return None, 0.0


class ScenicCrawler(BaseCrawler):
    """景区信息实时核验 — 三级降级链"""

    @classmethod
    def _get_source_type(cls) -> str:
        return "scenic"

    async def fetch(self, keyword: str, **kwargs) -> dict:
        """单 POI 核验"""
        city = kwargs.get("city", "")
        result = await self._fetch_single(keyword, city)
        return result

    async def fetch_all(self, poi_names: list[str], city: str = "") -> list[dict]:
        """
        分批并行核验多个 POI

        Args:
            poi_names: POI 名称列表
            city: 目的地城市

        Returns:
            ScenicInfo 字典列表
        """
        results = []
        for i in range(0, len(poi_names), BATCH_SIZE):
            batch = poi_names[i:i + BATCH_SIZE]
            batch_results = await asyncio.gather(*[
                self._fetch_single(poi, city) for poi in batch
            ], return_exceptions=True)
            for r in batch_results:
                if isinstance(r, Exception):
                    import logging
                    logging.getLogger("engine.crawler").error(f"POI 核验异常: {r}")
                    results.append(self._empty_result("未知", "爬取异常"))
                else:
                    results.append(r)
            await asyncio.sleep(0.5)  # 批次间隔
        return results

    async def _fetch_single(self, poi_name: str, city: str = "") -> dict:
        """单 POI 三级核验"""
        cache_key = self._cache_key(poi_name)
        cached = self._load_cache(cache_key)
        if cached and not self.force_refresh:
            return cached

        result = None

        # 第 1 级：景区官网 / 文旅局
        result = await self._fetch_from_official(poi_name, city)

        # 第 2 级：百度百科
        if not result:
            result = await self._fetch_from_baike(poi_name)

        # 第 3 级（兜底）：搜索引擎
        if not result:
            result = await self._fetch_from_search(poi_name)

        # 全部失败
        if not result:
            stale = self._load_cache_ignore_ttl(cache_key)
            if stale:
                result = stale
                result["_warning"] = "数据可能过期，请出发前核实"
            else:
                result = self._empty_result(poi_name, "暂无实时数据")
                self._save_cache(cache_key, result)
                return result

        self._save_cache(cache_key, result)
        return result

    async def _fetch_from_official(self, poi_name: str, city: str) -> dict | None:
        """第 1 级：景区官网 / 文旅局搜索"""
        try:
            encoded = quote(f"{poi_name} 官方网站")
            url = f"https://www.baidu.com/s?wd={encoded}"
            text = await self._request(url, source_tag="search")
            if text:
                content = text
                ticket_match = re.search(r'(\d+[-\~]\d*)?\s*元', content)
                hours_match = re.search(r'(\d{1,2}:\d{2})\s*[-–—]\s*(\d{1,2}:\d{2})', content)
                if ticket_match or hours_match:
                    return self._build_result(poi_name, content,
                                              confidence=0.7,
                                              source_label="搜索引擎(官网片段)",
                                              source_url=url)
        except Exception:
            pass
        return None

    async def _fetch_from_baike(self, poi_name: str) -> dict | None:
        """第 2 级：百度百科"""
        try:
            encoded = quote(poi_name)
            url = f"https://baike.baidu.com/item/{encoded}"
            text = await self._request(url, source_tag="baike")
            if not text:
                return None
            soup = BeautifulSoup(text, "lxml")

            ticket_price = None
            opening_hours = None

            # 从百科信息框提取
            for dt in soup.find_all("dt", class_="basicInfo-item"):
                label = dt.get_text(strip=True)
                dd = dt.find_next("dd", class_="basicInfo-item")
                if not dd:
                    continue
                value = dd.get_text(strip=True)
                if "门票" in label or "票价" in label:
                    ticket_price = value
                elif "开放时间" in label or "营业时间" in label:
                    opening_hours = value

            # 从百科提取坐标/简介/看点
            lat, lng = self._extract_coords(soup)
            description = self._extract_description(soup, poi_name)
            highlights = self._extract_highlights(soup)
            booking_channel = self._extract_booking_channel(soup)

            if ticket_price or opening_hours:
                price_norm, price_conf = _normalize_price(ticket_price)
                hours_norm, hours_conf = _normalize_hours(opening_hours)
                overall_conf = max(price_conf, hours_conf, 0.5)

                return {
                    "name": poi_name,
                    "ticket_price": price_norm,
                    "ticket_price_confidence": price_conf,
                    "opening_hours": hours_norm,
                    "opening_hours_confidence": hours_conf,
                    "description": description,
                    "highlights": highlights,
                    "booking_channel": booking_channel or "景区公众号/官网",
                    "duration_hours": 2.0,
                    "lat": lat,
                    "lng": lng,
                    "overall_confidence": overall_conf,
                    "source": url,
                    "source_label": "百度百科",
                    "verified_at": datetime.now().isoformat(),
                    "_warning": "",
                }

            return None

        except Exception:
            return None

    async def _fetch_from_search(self, poi_name: str) -> dict | None:
        """第 3 级：搜索引擎兜底"""
        try:
            encoded = quote(f"{poi_name} 门票 开放时间")
            url = f"https://www.bing.com/search?q={encoded}"
            text = await self._request(url, source_tag="search")
            if not text:
                return None

            price_norm, price_conf = _normalize_price(text)
            hours_norm, hours_conf = _normalize_hours(text)

            if price_norm is not None or hours_norm is not None:
                overall_conf = max(price_conf, hours_conf, 0.2)
                return {
                    "name": poi_name,
                    "ticket_price": price_norm if price_conf > 0 else None,
                    "ticket_price_confidence": price_conf,
                    "opening_hours": hours_norm if hours_conf > 0 else None,
                    "opening_hours_confidence": hours_conf,
                    "description": "",
                    "duration_hours": 2.0,
                    "overall_confidence": overall_conf,
                    "source": url,
                    "source_label": "搜索引擎(非官方)",
                    "verified_at": datetime.now().isoformat(),
                    "_warning": "票价/开放时间为搜索引擎估算，请出发前核实" if overall_conf < 0.5 else "",
                }
            return None

        except Exception:
            return None

    def _extract_description(self, soup: BeautifulSoup, poi_name: str) -> str:
        """从百科页面提取简介"""
        for meta in soup.find_all("meta"):
            if meta.get("name") == "description":
                return meta.get("content", "")[:300]
        for para in soup.find_all("div", class_="para"):
            text = para.get_text(strip=True)
            if len(text) > 40 and poi_name[:2] in text:
                return text[:300]
        return ""

    def _extract_coords(self, soup: BeautifulSoup) -> tuple[float | None, float | None]:
        """从百科页面提取经纬度坐标"""
        for dt in soup.find_all("dt", class_="basicInfo-item"):
            label = dt.get_text(strip=True)
            if "坐标" in label:
                dd = dt.find_next("dd", class_="basicInfo-item")
                if dd:
                    text_val = dd.get_text(strip=True)
                    match = re.search(
                        r'北纬\s*(\d+\.?\d*).*?东经\s*(\d+\.?\d*)', text_val,
                    )
                    if match:
                        return float(match.group(1)), float(match.group(2))
                    nums = re.findall(r'(\d+\.\d+)', text_val)
                    if len(nums) >= 2:
                        return float(nums[0]), float(nums[1])
        return None, None

    def _extract_highlights(self, soup: BeautifulSoup) -> str:
        """从百科提取景点核心看点"""
        for heading in soup.find_all(["h2", "h3", "dt"]):
            if "景点" in heading.get_text(strip=True):
                ul = heading.find_next(["ul", "ol", "dl", "div"])
                if ul:
                    text = ul.get_text(strip=True)[:200]
                    if len(text) > 10:
                        return text
        return ""

    def _extract_booking_channel(self, soup: BeautifulSoup) -> str:
        """从百科提取购票/预约渠道"""
        text = soup.get_text()[:3000]
        for kw in ["预约", "购票", "门票预订", "公众号"]:
            idx = text.find(kw)
            if idx > 0:
                snippet = text[max(0, idx - 20):idx + 80]
                return snippet.strip()[:80]
        return ""

    def _build_result(self, poi_name: str, content: str,
                      confidence: float, source_label: str,
                      source_url: str) -> dict:
        price_norm, price_conf = _normalize_price(content)
        hours_norm, hours_conf = _normalize_hours(content)
        return {
            "name": poi_name,
            "ticket_price": price_norm,
            "ticket_price_confidence": price_conf,
            "opening_hours": hours_norm,
            "opening_hours_confidence": hours_conf,
            "description": "",
            "highlights": "",
            "booking_channel": "",
            "duration_hours": 2.0,
            "lat": None,
            "lng": None,
            "overall_confidence": confidence,
            "source": source_url,
            "source_label": source_label,
            "verified_at": datetime.now().isoformat(),
            "_warning": "",
        }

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
            "source_label": "无数据",
            "verified_at": datetime.now().isoformat(),
            "_warning": warning,
        }