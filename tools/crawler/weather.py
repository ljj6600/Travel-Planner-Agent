"""实时天气查询 — 中国天气网 → wttr.in"""
import re
import json
from urllib.parse import quote
from datetime import datetime
from .base import BaseCrawler


_CITY_CODE_MAP = {
    "北京": "101010100", "上海": "101020100", "广州": "101280101",
    "深圳": "101280601", "成都": "101270101", "杭州": "101210101",
    "西安": "101110101", "重庆": "101040100", "武汉": "101200101",
    "长沙": "101250101", "南京": "101190101", "苏州": "101190401",
    "昆明": "101290101", "大理": "101290201", "丽江": "101291301",
    "厦门": "101230201", "青岛": "101120201", "大连": "101070201",
    "三亚": "101310201", "哈尔滨": "101050101",
}


class WeatherCrawler(BaseCrawler):
    """实时天气预报"""

    @classmethod
    def _get_source_type(cls) -> str:
        return "weather"

    async def fetch(self, keyword: str, **kwargs) -> dict:
        cache_key = self._cache_key(keyword)
        cached = self._load_cache(cache_key)
        if cached and not self.force_refresh:
            return cached

        result = await self._fetch_from_weather_cn(keyword)

        if not result:
            result = await self._fetch_from_wttr(keyword)

        if not result:
            result = {
                "city": keyword,
                "forecast": [],
                "tips": "天气数据暂未获取到",
                "source_label": "无数据",
                "verified_at": datetime.now().isoformat(),
                "_warning": "天气数据获取失败",
            }
        else:
            result["verified_at"] = datetime.now().isoformat()

        self._save_cache(cache_key, result)
        return result

    async def _fetch_from_weather_cn(self, city: str) -> dict | None:
        """中国天气网 7 天预报"""
        try:
            code = _CITY_CODE_MAP.get(city)
            if not code:
                return None

            url = f"http://www.weather.com.cn/weather/{code}.shtml"
            text = await self._request(url, source_tag="weather")
            if not text:
                return None

            from bs4 import BeautifulSoup
            soup = BeautifulSoup(text, "lxml")
            ul = soup.find("ul", class_="t", id="7d")
            if not ul:
                ul = soup.find("ul", class_="clearfix")

            forecast = []
            if ul:
                for li in ul.find_all("li"):
                    date_el = li.find("h1")
                    if not date_el:
                        continue
                    date_str = date_el.get_text(strip=True)
                    weather_el = li.find("p", class_="wea")
                    weather_str = weather_el.get_text(strip=True) if weather_el else ""
                    temp_el = li.find("span")
                    temp_low_el = li.find("i")
                    temp_high = temp_el.get_text(strip=True) if temp_el else ""
                    temp_low = temp_low_el.get_text(strip=True) if temp_low_el else ""
                    forecast.append({
                        "date": date_str,
                        "weather": weather_str,
                        "temp_high": temp_high,
                        "temp_low": temp_low,
                    })

            if forecast:
                tips = self._generate_tips(forecast)
                return {
                    "city": city,
                    "forecast": forecast,
                    "tips": tips,
                    "source_label": "中国天气网",
                    "source_url": url,
                    "verified_at": datetime.now().isoformat(),
                    "_warning": "",
                }
            return None

        except Exception:
            return None

    async def _fetch_from_wttr(self, city: str) -> dict | None:
        """wttr.in JSON API（无需 key）"""
        try:
            encoded = quote(city)
            url = f"https://wttr.in/{encoded}?format=j1"
            text = await self._request(url, source_tag="weather")
            if not text:
                return None

            data = json.loads(text)
            forecasts = []
            for day_data in data.get("weather", []):
                date_str = day_data.get("date", "")
                temp_high = day_data.get("maxtempC", "")
                temp_low = day_data.get("mintempC", "")
                descs = []
                for hour in day_data.get("hourly", []):
                    desc = hour.get("weatherDesc", [{}])[0].get("value", "")
                    if desc and desc not in descs:
                        descs.append(desc)
                forecasts.append({
                    "date": date_str,
                    "weather": "转".join(descs[:2]) if descs else "",
                    "temp_high": f"{temp_high}°C" if temp_high else "",
                    "temp_low": f"{temp_low}°C" if temp_low else "",
                })

            if forecasts:
                tips = self._generate_tips(forecasts)
                return {
                    "city": city,
                    "forecast": forecasts,
                    "tips": tips,
                    "source_label": "wttr.in",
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