import abc
import hashlib
import json
import os
import random
import time
import logging
import asyncio
from pathlib import Path
from datetime import datetime, timedelta
from typing import Optional

import httpx

CACHE_DIR = Path(__file__).parent.parent.parent / "cache"

# 缓存 TTL 基准值
CACHE_TTL = {
    "poi_finder": timedelta(hours=24),
    "scenic": timedelta(hours=72),
    "transport": timedelta(hours=6),
    "weather": timedelta(hours=6),
    "hotel": timedelta(days=7),
    "dining": timedelta(days=7),
}

MAX_CACHE_SIZE_MB = 100

logger = logging.getLogger("engine.crawler")

_anti_crawl_cooldown: dict[str, float] = {}  # source_tag → cooldown_until_timestamp


def _check_cooldown(source_tag: str) -> bool:
    """检查某数据源是否处于反爬冷却中（返回 True 表示应跳过）"""
    cooldown_until = _anti_crawl_cooldown.get(source_tag, 0)
    return time.time() < cooldown_until


def _set_cooldown(source_tag: str, seconds: int = 30):
    """触发反爬冷却，指定秒数内跳过该数据源"""
    _anti_crawl_cooldown[source_tag] = time.time() + seconds
    logger.warning(f"{source_tag} 触发反爬冷却 {seconds}s")


def _ttl_jitter(base: timedelta) -> timedelta:
    """TTL 加 ±10% 随机偏移，防缓存雪崩"""
    total_seconds = base.total_seconds()
    jitter = total_seconds * random.uniform(-0.1, 0.1)
    return timedelta(seconds=total_seconds + jitter)


class BaseCrawler(abc.ABC):
    """爬虫抽象基类 — 反爬 + 并发 + 重试 + 日志"""

    # UA 池（移动端 + PC，多浏览器）
    USER_AGENTS = [
        # Chrome 120 Windows
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        # Chrome 120 macOS
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36",
        # Firefox 121 Windows
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:121.0) Gecko/20100101 Firefox/121.0",
        # Firefox 121 macOS
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:121.0) Gecko/20100101 Firefox/121.0",
        # Safari 17 macOS
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Safari/605.1.15",
        # Edge 120 Windows
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.0.0 Safari/537.36 Edg/120.0.0.0",
        # iPhone Safari
        "Mozilla/5.0 (iPhone; CPU iPhone OS 17_2 like Mac OS X) AppleWebKit/605.1.15 (KHTML, like Gecko) Version/17.2 Mobile/15E148 Safari/604.1",
        # Android Chrome
        "Mozilla/5.0 (Linux; Android 14; Pixel 8) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/120.0.6099.230 Mobile Safari/537.36",
    ]

    # 全局并发池 — 所有爬虫实例共享
    _global_semaphore = asyncio.Semaphore(20)

    # 按数据源的并发上限与超时配置
    SOURCE_CONFIG = {
        "official":  {"max_concurrency": 5,  "timeout": 5,   "retry": 3},
        "baike":     {"max_concurrency": 10, "timeout": 10,  "retry": 1},
        "search":    {"max_concurrency": 10, "timeout": 15,  "retry": 3},
        "mafengwo":  {"max_concurrency": 3,  "timeout": 8,   "retry": 2},
        "weather":   {"max_concurrency": 3,  "timeout": 10,  "retry": 2},
        "hotel":     {"max_concurrency": 5,  "timeout": 10,  "retry": 2},
        "dining":    {"max_concurrency": 5,  "timeout": 10,  "retry": 2},
        "transport": {"max_concurrency": 3,  "timeout": 8,   "retry": 2},
    }

    def __init__(self, force_refresh: bool = False):
        self.force_refresh = force_refresh
        self.last_request_time: datetime | None = None
        CACHE_DIR.mkdir(parents=True, exist_ok=True)

    @classmethod
    @abc.abstractmethod
    def _get_source_type(cls) -> str:
        """数据源类型标识（用于缓存键）"""
        ...

    @abc.abstractmethod
    async def fetch(self, keyword: str, **kwargs) -> dict:
        """主入口：获取并返回结构化数据"""
        ...

    # ── 缓存管理 ──────────────────────────────────────────────

    def _cache_key(self, identifier: str) -> str:
        raw = f"{self._get_source_type()}_{identifier}"
        return hashlib.md5(raw.encode("utf-8")).hexdigest()

    def _cache_path(self, key: str) -> Path:
        return CACHE_DIR / f"{key}.json"

    def _load_cache(self, key: str) -> Optional[dict]:
        """读取缓存（校验 TTL + TTL 抖动），过期/损坏返回 None"""
        if self.force_refresh:
            return None
        path = self._cache_path(key)
        if not path.exists():
            return None
        try:
            data = json.loads(path.read_text("utf-8"))
            cached_at = datetime.fromisoformat(data["_cached_at"])
            ttl_seconds = data.get("_ttl_seconds", CACHE_TTL.get(self._get_source_type(), timedelta(days=1)).total_seconds())
            if datetime.now() - cached_at > timedelta(seconds=ttl_seconds):
                return None
            return data["payload"]
        except (json.JSONDecodeError, KeyError, ValueError):
            return None

    def _load_cache_ignore_ttl(self, key: str) -> Optional[dict]:
        """强制读取缓存（忽略 TTL），用于网络失败时兜底"""
        path = self._cache_path(key)
        if not path.exists():
            return None
        try:
            return json.loads(path.read_text("utf-8"))["payload"]
        except (json.JSONDecodeError, KeyError):
            return None

    def _save_cache(self, key: str, payload: dict):
        """原子写入缓存：临时文件 → rename + TTL 抖动"""
        path = self._cache_path(key)
        temp_path = path.with_suffix(f".tmp.{os.getpid()}")
        base_ttl = CACHE_TTL.get(self._get_source_type(), timedelta(days=1))
        ttl_with_jitter = _ttl_jitter(base_ttl)
        data = {
            "_cached_at": datetime.now().isoformat(),
            "_ttl_seconds": ttl_with_jitter.total_seconds(),
            "payload": payload,
        }
        try:
            temp_path.write_text(json.dumps(data, ensure_ascii=False), "utf-8")
            os.replace(temp_path, path)
        except OSError as e:
            logger.error(f"缓存写入失败 {key}: {e}")
        self._enforce_cache_limit()

    @classmethod
    def clean_expired_cache(cls, force: bool = False):
        """清理过期/损坏缓存文件"""
        if not CACHE_DIR.exists():
            return
        if force:
            import shutil
            shutil.rmtree(CACHE_DIR)
            CACHE_DIR.mkdir(parents=True)
            return
        for cache_file in CACHE_DIR.glob("*.json"):
            try:
                data = json.loads(cache_file.read_text("utf-8"))
                cached_at = datetime.fromisoformat(data["_cached_at"])
                ttl_seconds = data.get("_ttl_seconds", 86400)
                if datetime.now() - cached_at > timedelta(seconds=ttl_seconds):
                    cache_file.unlink()
            except (json.JSONDecodeError, KeyError, ValueError, OSError):
                cache_file.unlink()

    @classmethod
    def _enforce_cache_limit(cls):
        """LRU 淘汰：缓存超过 100MB 时删除最旧的 20% 文件"""
        if not CACHE_DIR.exists():
            return
        total = sum(f.stat().st_size for f in CACHE_DIR.glob("*.json") if f.is_file())
        if total <= MAX_CACHE_SIZE_MB * 1024 * 1024:
            return
        files = sorted(
            [f for f in CACHE_DIR.glob("*.json") if f.is_file()],
            key=lambda f: f.stat().st_mtime,
        )
        remove_count = max(1, len(files) // 5)
        for f in files[:remove_count]:
            f.unlink()

    # ── 反爬与请求控制 ─────────────────────────────────────────

    async def _rate_limit(self, base_interval: float = 1.0):
        """随机间隔抖动：base ± 50%"""
        if self.last_request_time:
            elapsed = (datetime.now() - self.last_request_time).total_seconds()
            jitter = base_interval * random.uniform(0.5, 1.5)
            if elapsed < jitter:
                await asyncio.sleep(jitter - elapsed + 0.1)
        self.last_request_time = datetime.now()

    def _detect_anti_crawl(self, text: str, status_code: int) -> bool:
        """检测反爬特征，返回 True 表示检测到反爬"""
        if status_code in (403, 429, 503):
            return True
        signals = [
            "安全验证", "访问频繁", "访问太频繁", "请输入验证码",
            "人机验证", "请求过于频繁", "verify you are human",
            "rate limit", "too many requests",
            "您的IP访问频率过高", "请稍后再试", "检测到非人类访问",
            "reCAPTCHA", "滑块验证", "点选验证",
        ]
        for sig in signals:
            if sig.lower() in text.lower():
                return True
        # 空响应 / 异常页面
        if not text or text.strip() == "" or "<html><body>403</body></html>" in text:
            return True
        return False

    async def _request(self, url: str, source_tag: str = "official",
                       extra_headers: dict | None = None) -> str | None:
        """统一 HTTP GET：全链路反爬 + 并发控制

        Args:
            url: 请求 URL
            source_tag: SOURCE_CONFIG 的键名（决定超时/重试）
            extra_headers: 额外的请求头

        Returns:
            响应文本，失败返回 None
        """
        # 反爬冷却检查
        if _check_cooldown(source_tag):
            logger.warning(f"[{source_tag}] 跳过（冷却中）: {url}")
            return None

        config = self.SOURCE_CONFIG.get(source_tag, self.SOURCE_CONFIG["official"])
        timeout = config["timeout"]
        retry_count = config["retry"]

        async with self._global_semaphore:
            await self._rate_limit()
            headers = {
                "User-Agent": random.choice(self.USER_AGENTS),
                "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,*/*;q=0.8",
                "Accept-Language": "zh-CN,zh;q=0.9,en;q=0.8",
                "Cache-Control": "no-cache",
            }
            if extra_headers:
                headers.update(extra_headers)

            for attempt in range(retry_count + 1):
                try:
                    async with httpx.AsyncClient(timeout=timeout, follow_redirects=True) as client:
                        resp = await client.get(url, headers=headers)

                    # 反爬检测
                    if self._detect_anti_crawl(resp.text, resp.status_code):
                        logger.warning(f"[{source_tag}] 反爬拦截 {url} (status={resp.status_code})")
                        _set_cooldown(source_tag, seconds=30)
                        if attempt < retry_count:
                            wait = min(2 ** attempt * 5, 30)
                            logger.info(f"冷却 {wait}s 后重试...")
                            await asyncio.sleep(wait)
                            continue
                        return None

                    resp.raise_for_status()
                    return resp.text

                except httpx.TimeoutException:
                    logger.warning(f"[{source_tag}] 超时 {url} (attempt {attempt+1}/{retry_count+1})")
                    if attempt < retry_count:
                        await asyncio.sleep(2 ** attempt)
                        continue
                    return None
                except httpx.RequestError as e:
                    logger.warning(f"[{source_tag}] 请求失败 {url}: {e}")
                    if attempt < retry_count:
                        await asyncio.sleep(2 ** attempt)
                        continue
                    return None

            return None

    async def _parse_json(self, text: str | None) -> dict | None:
        """安全 JSON 解析"""
        if not text:
            return None
        try:
            return json.loads(text)
        except json.JSONDecodeError:
            return None


def clean_expired_cache(force: bool = False):
    """清理所有爬虫类型的过期缓存"""
    BaseCrawler.clean_expired_cache(force=force)