"""天气预报 — 仅使用国家级官方来源

数据源：
  中国气象局（国家气象中心）weather.com.cn — 唯一权威天气预报来源
  仅支持已编码的 21 个主要城市，其他城市返回「暂无官方最新信息」

来源说明：weather.com.cn 为国家气象中心（CMA下属）官方运营平台，非商业网站
"""
import re
import json
from datetime import datetime
from .base import BaseCrawler


# 城市代码（中国气象局官方编码）
_CITY_CODE_MAP = {
    "北京": "101010100", "上海": "101020100", "广州": "101280101",
    "深圳": "101280601", "成都": "101270101", "杭州": "101210101",
    "西安": "101110101", "重庆": "101040100", "武汉": "101200101",
    "长沙": "101250101", "南京": "101190101", "苏州": "101190401",
    "昆明": "101290101", "大理": "101290201", "丽江": "101291301",
    "厦门": "101230201", "青岛": "101120201", "大连": "101070201",
    "三亚": "101310201", "哈尔滨": "101050101",
    "南昌": "101240101",
}


class WeatherCrawler(BaseCrawler):
    """天气预报 — 中国气象局官方"""

    @classmethod
    def _get_source_type(cls) -> str:
        return "weather"

    async def fetch(self, keyword: str, **kwargs) -> dict:
        cache_key = self._cache_key(keyword)
        cached = self._load_cache(cache_key)
        if cached and not self.force_refresh:
            return cached

        # 仅使用中国气象局国家气象中心官方平台
        result = await self._fetch_from_cma(keyword)

        if not result:
            result = {
                "city": keyword,
                "forecast": [],
                "tips": "暂无官方天气信息",
                "source_label": "暂无官方最新信息",
                "verified_at": datetime.now().isoformat(),
                "_warning": "该城市暂无中国气象局官方天气预报数据，建议通过中国气象局官网（www.cma.gov.cn）查询",
            }
        else:
            result["verified_at"] = datetime.now().isoformat()

        self._save_cache(cache_key, result)
        return result

    async def _fetch_from_cma(self, city: str) -> dict | None:
        """中国气象局（weather.com.cn）7天预报

        weather.com.cn 为国家气象中心（中国气象局下属事业单位）官方平台。
        从页面嵌入的 JSON 数据中解析逐小时天气预报并聚合为每日预报。
        """
        try:
            code = _CITY_CODE_MAP.get(city)
            if not code:
                return None

            url = f"https://www.weather.com.cn/weather/{code}.shtml"
            text = await self._request(url, source_tag="weather")
            if not text:
                return None

            # 提取页面中所有 JSON 数组（包含逐小时天气预报数据）
            # 数据格式: "25日08时,d01,多云,27℃,南风,<3级,3"
            forecast = []
            seen_days = set()
            day_hourly = {}  # date -> list of (weather, temp)

            # 从页面提取所有 JSON 字符串数组
            for m in re.finditer(r'\["[^[\]]*?"(?:\s*,\s*"[^[\]]*?")*\]', text):
                try:
                    arr = json.loads('[' + m.group().strip('[]') + ']')
                except (json.JSONDecodeError, TypeError):
                    arr = re.findall(r'"([^"]+)"', m.group())
                for entry in arr:
                    # 解析 "25日08时,d01,多云,27℃,南风,<3级,3"
                    parts = str(entry).split(',')
                    if len(parts) >= 7:
                        date_hour = parts[0].strip()  # "25日08时"
                        weather = parts[2].strip()     # "多云"
                        temp_raw = parts[3].strip()    # "27℃"

                        # 提取日期部分 "25日"
                        date_match = re.match(r'(\d{1,2}日)', date_hour)
                        if not date_match:
                            continue
                        day_str = date_match.group(1)

                        # 提取温度数字
                        temp_num = re.sub(r'[°℃]', '', temp_raw)
                        try:
                            temp_val = int(temp_num)
                        except (ValueError, TypeError):
                            continue

                        if day_str not in day_hourly:
                            day_hourly[day_str] = []
                        day_hourly[day_str].append((weather, temp_val))

            # 聚合逐小时数据为每日预报（取最高/最低温度，主要天气现象）
            for day_str, entries in day_hourly.items():
                if day_str in seen_days:
                    continue
                seen_days.add(day_str)

                temps = [e[1] for e in entries]
                weathers = [e[0] for e in entries]
                max_temp = max(temps) if temps else None
                min_temp = min(temps) if temps else None
                # 取出现最多的天气
                main_weather = max(set(weathers), key=weathers.count) if weathers else ""

                forecast.append({
                    "date": day_str,
                    "weather": main_weather,
                    "temp_high": f"{max_temp}°C" if max_temp is not None else "",
                    "temp_low": f"{min_temp}°C" if min_temp is not None else "",
                })

                if len(forecast) >= 7:
                    break

            if forecast:
                tips = self._generate_tips(forecast)
                return {
                    "city": city,
                    "forecast": forecast[:7],
                    "tips": tips,
                    "source_label": "中国气象局·国家气象中心（weather.com.cn）",
                    "source_url": url,
                    "verified_at": datetime.now().isoformat(),
                    "_warning": "",
                }
            return None

        except Exception:
            return None

    @staticmethod
    def _generate_tips(forecast: list[dict]) -> str:
        temps = []
        weathers = set()
        for f in forecast:
            w = f.get("weather", "")
            if w:
                weathers.add(w)
            for key in ("temp_high", "temp_low"):
                val = str(f.get(key, ""))
                nums = re.findall(r'(\d+)', val)
                for n in nums:
                    temps.append(int(n))

        tips = []
        if temps:
            avg_temp = sum(temps) / len(temps)
            if avg_temp > 30:
                tips.append("高温天气，注意防暑")
            elif avg_temp < 5:
                tips.append("低温天气，注意保暖")
            else:
                tips.append(f"气温舒适（平均{avg_temp:.0f}°C）")

        if any("雨" in w for w in weathers):
            tips.append("有雨，请携带雨具")
        if any("雪" in w for w in weathers):
            tips.append("有雪，注意出行安全")

        return "；".join(tips) if tips else ""
