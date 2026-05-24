"""实时爬虫模块测试 — 不依赖外部网络，仅测试基类和工具函数"""
import sys
import os
sys.path.insert(0, os.path.abspath(os.path.join(os.path.dirname(__file__), "..", "..")))

import pytest
import asyncio
from tools.crawler.base import BaseCrawler, CACHE_TTL, clean_expired_cache, _ttl_jitter
from datetime import timedelta


def test_cache_ttl_defined():
    assert "poi_finder" in CACHE_TTL
    assert "scenic" in CACHE_TTL
    assert "transport" in CACHE_TTL
    assert "weather" in CACHE_TTL
    from datetime import timedelta
    assert CACHE_TTL["poi_finder"] == timedelta(hours=12)
    assert CACHE_TTL["weather"] == timedelta(hours=3)


def test_ttl_jitter():
    base = timedelta(hours=24)
    results = set()
    for _ in range(100):
        jittered = _ttl_jitter(base)
        results.add(round(jittered.total_seconds()))
    min_val = min(results)
    max_val = max(results)
    # 验证在 ±10% 范围内
    assert min_val >= 24 * 3600 * 0.9
    assert max_val <= 24 * 3600 * 1.1


def test_cache_key_uniqueness():
    class MockCrawler(BaseCrawler):
        @classmethod
        def _get_source_type(cls) -> str:
            return "test"
        async def fetch(self, keyword, **kwargs):
            return {}

    c = MockCrawler()
    key1 = c._cache_key("兵马俑")
    key2 = c._cache_key("西安城墙")
    assert len(key1) == 32
    assert key1 != key2


def test_cache_key_consistency():
    class MockCrawler(BaseCrawler):
        @classmethod
        def _get_source_type(cls) -> str:
            return "test"
        async def fetch(self, keyword, **kwargs):
            return {}

    c = MockCrawler()
    key1 = c._cache_key("兵马俑")
    key2 = c._cache_key("兵马俑")
    assert key1 == key2


def test_load_cache_nonexistent():
    class MockCrawler(BaseCrawler):
        @classmethod
        def _get_source_type(cls) -> str:
            return "test_none"
        async def fetch(self, keyword, **kwargs):
            return {}

    c = MockCrawler()
    assert c._load_cache("nonexistent_key_12345") is None


def test_detect_anti_crawl():
    class MockCrawler(BaseCrawler):
        @classmethod
        def _get_source_type(cls) -> str:
            return "test"
        async def fetch(self, keyword, **kwargs):
            return {}

    c = MockCrawler()
    assert c._detect_anti_crawl("安全验证", 200) is True
    assert c._detect_anti_crawl("正常页面", 200) is False
    assert c._detect_anti_crawl("正常页面", 403) is True
    assert c._detect_anti_crawl("正常页面", 429) is True
    assert c._detect_anti_crawl("正常页面", 503) is True
    assert c._detect_anti_crawl("verify you are human", 200) is True
    assert c._detect_anti_crawl("", 200) is True
    assert c._detect_anti_crawl("<html><body>403</body></html>", 200) is True
    assert c._detect_anti_crawl("正常内容", 200) is False


@pytest.mark.asyncio
async def test_parse_json():
    class MockCrawler(BaseCrawler):
        @classmethod
        def _get_source_type(cls) -> str:
            return "test"
        async def fetch(self, keyword, **kwargs):
            return {}

    c = MockCrawler()
    result = await c._parse_json('{"key": "value"}')
    assert result == {"key": "value"}

    result = await c._parse_json(None)
    assert result is None

    result = await c._parse_json("invalid json")
    assert result is None


def test_normalize_price():
    """测试 scenic.py 的票价标准化函数"""
    from tools.crawler.scenic import _normalize_price
    price, conf, source = _normalize_price("120元")
    assert price == 120.0
    assert conf == 1.0
    assert source == "official"
    price, conf, source = _normalize_price("免费")
    assert price == 0.0
    assert conf == 1.0
    assert source == "official"
    price, conf, source = _normalize_price("免票")
    assert price == 0.0
    price, conf, source = _normalize_price("暂无")
    assert price is None
    price, conf, source = _normalize_price(None)
    assert price is None
    price, conf, source = _normalize_price("待官方核验")
    assert price is None


def test_normalize_hours():
    """测试 scenic.py 的开放时间标准化函数"""
    from tools.crawler.scenic import _normalize_hours
    hours, conf = _normalize_hours("08:30-17:00")
    assert hours == "08:30-17:00"
    assert conf == 1.0  # 官方数据源置信度1.0
    hours, conf = _normalize_hours("全天开放")
    assert hours == "00:00-23:59"
    hours, conf = _normalize_hours("24小时")
    assert hours == "00:00-23:59"
    hours, conf = _normalize_hours(None)
    assert hours is None
    hours, conf = _normalize_hours("待官方核验")
    assert hours is None
