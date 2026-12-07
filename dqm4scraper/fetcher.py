"""礼儀正しい HTTP フェッチャー。

- robots.txt を最初に取得し、Disallow のパスにはアクセスしない
- リクエスト間隔は最低 MIN_INTERVAL 秒
- 取得した HTML は data/cache/ に保存し、同じ URL を再取得しない
- User-Agent に連絡先（環境変数 DQM4_SCRAPER_CONTACT で上書き可）を含める
"""
from __future__ import annotations

import hashlib
import os
import time
import urllib.robotparser
from pathlib import Path
from urllib.parse import urlparse

import requests

BASE_URL = "https://gamewith.jp"
MIN_INTERVAL = 2.0  # 秒。これより短くしないこと
DEFAULT_CONTACT = "+https://github.com/seon46/dqm4"
CONTACT = os.environ.get("DQM4_SCRAPER_CONTACT", DEFAULT_CONTACT)
USER_AGENT = f"dqm4-personal-db-scraper/0.1 ({CONTACT})"

DATA_DIR = Path(os.environ.get("DQM4_DATA_DIR", "data"))
CACHE_DIR = DATA_DIR / "cache"


class DisallowedByRobots(Exception):
    pass


class Fetcher:
    def __init__(self, min_interval: float = MIN_INTERVAL, cache_dir: Path = CACHE_DIR):
        if min_interval < MIN_INTERVAL:
            raise ValueError(f"min_interval must be >= {MIN_INTERVAL}s")
        self.min_interval = min_interval
        self.cache_dir = cache_dir
        self.cache_dir.mkdir(parents=True, exist_ok=True)
        self.session = requests.Session()
        self.session.headers["User-Agent"] = USER_AGENT
        self._last_request = 0.0
        self._robots: urllib.robotparser.RobotFileParser | None = None

    # --- internals -------------------------------------------------------
    def _wait(self) -> None:
        elapsed = time.monotonic() - self._last_request
        if elapsed < self.min_interval:
            time.sleep(self.min_interval - elapsed)

    def _get(self, url: str) -> requests.Response:
        self._wait()
        try:
            resp = self.session.get(url, timeout=30)
        finally:
            self._last_request = time.monotonic()
        return resp

    def _load_robots(self) -> urllib.robotparser.RobotFileParser:
        if self._robots is None:
            rp = urllib.robotparser.RobotFileParser()
            resp = self._get(f"{BASE_URL}/robots.txt")
            if resp.status_code >= 400 and resp.status_code != 404:
                # 取得できない場合は安全側に倒して全拒否
                rp.parse(["User-agent: *", "Disallow: /"])
            else:
                rp.parse(resp.text.splitlines() if resp.status_code == 200 else [])
            self._robots = rp
        return self._robots

    def cache_path(self, url: str) -> Path:
        path = urlparse(url).path.strip("/").replace("/", "_") or "index"
        digest = hashlib.sha1(url.encode()).hexdigest()[:8]
        return self.cache_dir / f"{path}_{digest}.html"

    # --- public ----------------------------------------------------------
    def is_cached(self, url: str) -> bool:
        return self.cache_path(url).exists()

    def cache_age_days(self, url: str) -> float | None:
        """キャッシュの経過日数（未取得なら None）。"""
        cp = self.cache_path(url)
        return (time.time() - cp.stat().st_mtime) / 86400 if cp.exists() else None

    def is_stale(self, url: str, max_age_days: float) -> bool:
        age = self.cache_age_days(url)
        return age is None or age > max_age_days

    def fetch(self, url: str, max_age_days: float | None = None) -> str:
        """URL の HTML を返す。キャッシュがあればネットワークに出ない。

        max_age_days を指定すると、それより古いキャッシュだけ取り直す（取得に失敗したら例外。
        古いキャッシュは上書きされるまで残る）。
        """
        cp = self.cache_path(url)
        if cp.exists() and (max_age_days is None or not self.is_stale(url, max_age_days)):
            return cp.read_text(encoding="utf-8")
        if not self._load_robots().can_fetch(USER_AGENT, url):
            raise DisallowedByRobots(url)
        resp = self._get(url)
        resp.raise_for_status()
        resp.encoding = resp.encoding if resp.encoding and resp.encoding.lower() != "iso-8859-1" else "utf-8"
        html = resp.text
        tmp = cp.with_suffix(".tmp")
        tmp.write_text(html, encoding="utf-8")
        tmp.replace(cp)
        return html
