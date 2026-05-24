"""交通信息查询 — 仅使用官方来源

数据源：
  1. 中国铁路 12306（高铁/火车唯一权威）
  2. 已知线路参考数据（来自 12306 官方，非实时但可作为参考）

禁止来源：搜索引擎/商业购票平台（携程/去哪儿等）
"""
import re
import json
from urllib.parse import quote
from datetime import datetime
from .base import BaseCrawler


# 12306 车站代码映射（仅常用城市）
_STATION_CODES = {
    "北京": "BJP", "上海": "SHH", "广州": "GZQ", "深圳": "SZQ",
    "成都": "CDW", "重庆": "CQW", "西安": "XAY", "杭州": "HZH",
    "武汉": "WHN", "长沙": "CSQ", "南京": "NJH", "苏州": "SZH",
    "昆明": "KMM", "厦门": "XKS", "青岛": "QDK", "大连": "DHT",
    "哈尔滨": "HBB", "三亚": "SEQ", "贵阳": "GIW", "桂林": "GLZ",
    "兰州": "LZJ", "乌鲁木齐": "WAR", "拉萨": "LSO", "郑州": "ZZF",
    "济南": "JNK", "天津": "TJP", "沈阳": "SYT", "福州": "FZS",
    "南宁": "NNZ", "海口": "VUQ", "太原": "TYV", "石家庄": "SJP",
    "南昌": "NCG", "合肥": "HFH", "长春": "CCT", "呼和浩特": "HHC",
    "银川": "YIJ", "西宁": "XNO", "宁波": "NGH", "温州": "VRH",
}

class TransportCrawler(BaseCrawler):
    """实时交通查询 — 12306 官方数据"""

    @classmethod
    def _get_source_type(cls) -> str:
        return "transport"

    async def fetch(self, keyword: str, **kwargs) -> dict:
        cache_key = self._cache_key(keyword)
        cached = self._load_cache(cache_key)
        if cached and not self.force_refresh:
            return cached

        parts = re.split(r'[→\-到至]', keyword)
        origin = parts[0].strip() if len(parts) > 0 else ""
        dest = parts[1].strip() if len(parts) > 1 else ""

        # 第 1 级：12306 实时查询
        result = await self._fetch_from_12306(origin, dest)

        # 第 2 级：无实时数据 → 返回不可用
        # 不降级到历史参考数据——实时性优先原则
        if not result:
            result = {
                "route": f"{origin}→{dest}",
                "mode": "",
                "duration": "",
                "price_range": [],
                "is_real_time": False,
                "data_unavailable": True,
                "source_label": "暂无官方最新信息",
                "source_url": "https://www.12306.cn",
                "verified_at": datetime.now().isoformat(),
                "_warning": "暂无官方最新交通信息，请通过 12306 官网（www.12306.cn）查询",
            }

        result["verified_at"] = datetime.now().isoformat()
        self._save_cache(cache_key, result)
        return result

    async def _fetch_from_12306(self, origin: str, dest: str) -> dict | None:
        """12306 实时余票查询

        使用 12306 官方公开查询接口。先初始化会话获取 cookie，
        再查询余票数据。若返回非 JSON（反爬/登录页）则降级到已知线路。
        """
        try:
            from_code = _STATION_CODES.get(origin)
            to_code = _STATION_CODES.get(dest)
            if not from_code or not to_code:
                return None

            from datetime import datetime, timedelta
            tomorrow = (datetime.now() + timedelta(days=1)).strftime("%Y-%m-%d")

            # Step 1: 初始化会话（获取 12306 session cookies）
            from httpx import AsyncClient, Headers
            session_headers = {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 Chrome/120.0.0.0 Safari/537.36",
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
            }

            async with AsyncClient(timeout=10, follow_redirects=True) as client:
                # 先访问首页获取 cookie
                await client.get("https://kyfw.12306.cn/otn/", headers=session_headers)

                # Step 2: 查询余票
                query_url = (f"https://kyfw.12306.cn/otn/leftTicket/queryZ?"
                             f"leftTicketDTO.train_date={tomorrow}"
                             f"&leftTicketDTO.from_station={from_code}"
                             f"&leftTicketDTO.to_station={to_code}"
                             f"&purpose_codes=ADULT")

                query_headers = {
                    **session_headers,
                    "Accept": "application/json",
                    "Referer": f"https://kyfw.12306.cn/otn/leftTicket/init?linktypeid=dc&fs={origin}&ts={dest}&date={tomorrow}",
                }
                resp = await client.get(query_url, headers=query_headers)
                text = resp.text

            if not text:
                return None

            # 检查是否为 JSON 响应
            if text.strip().startswith("{"):
                data = json.loads(text)
                if data.get("status") is not True:
                    return None
                trains_data = data.get("data", {}).get("result", [])
            else:
                # 非 JSON（登录页/反爬），静默降级
                return None

            trains = []
            prices = []

            for train_str in trains_data[:10]:
                fields = train_str.split("|")
                if len(fields) < 26:
                    continue

                train_no = fields[3]
                dep_time = fields[8]
                arr_time = fields[9]
                duration = fields[10]

                # 各座位等级票价（可能与实际略有出入，为12306官方数据）
                seat_types = {
                    "商务座": fields[32] if len(fields) > 32 else "",
                    "一等座": fields[31] if len(fields) > 31 else "",
                    "二等座": fields[30] if len(fields) > 30 else "",
                    "无座": fields[26] if len(fields) > 26 else "",
                }
                seat_prices = {k: v for k, v in seat_types.items() if v}

                if seat_prices:
                    valid_prices = [float(v) for v in seat_prices.values() if v]
                    prices.extend(valid_prices)

                trains.append({
                    "train_no": train_no,
                    "departure": dep_time,
                    "arrival": arr_time,
                    "duration": duration,
                    "seats": seat_prices,
                })

            if trains:
                price_range = [min(prices), max(prices)] if prices else []
                return {
                    "route": f"{origin}→{dest}",
                    "mode": "高铁/动车",
                    "duration": trains[0].get("duration", ""),
                    "price_range": price_range,
                    "trains": trains,
                    "is_real_time": True,
                    "frequency": f"已查到 {len(trains)} 个车次",
                    "source_label": "中国铁路12306（实时数据）",
                    "source_url": "https://kyfw.12306.cn",
                    "verified_at": datetime.now().isoformat(),
                    "_warning": "",
                }

            return None

        except Exception as e:
            import logging
            logging.getLogger("engine.crawler").info(f"12306 查询暂不可用 {origin}→{dest}: {e}")
            return None
