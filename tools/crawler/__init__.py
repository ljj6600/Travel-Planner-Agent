"""爬虫工具包 — 每个模块封装为一个 tp_fetch_* 工具"""
from .base import BaseCrawler, clean_expired_cache
from .scenic import ScenicCrawler
from .transport import TransportCrawler
from .hotel import HotelCrawler
from .dining import DiningCrawler
from .weather import WeatherCrawler
from .poi_finder import PoiFinder

__all__ = [
    "BaseCrawler", "clean_expired_cache",
    "ScenicCrawler", "TransportCrawler", "HotelCrawler",
    "DiningCrawler", "WeatherCrawler", "PoiFinder",
]
