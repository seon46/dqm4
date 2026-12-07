import os
import tempfile
import time
import unittest
from pathlib import Path

from dqm4scraper.fetcher import Fetcher


class FetcherCacheTest(unittest.TestCase):
    def test_interval_cannot_be_shortened(self):
        with self.assertRaises(ValueError):
            Fetcher(min_interval=1.0, cache_dir=Path(tempfile.mkdtemp()))

    def test_stale_detection_and_cache_hit(self):
        f = Fetcher(cache_dir=Path(tempfile.mkdtemp()))
        url = "https://gamewith.jp/monsters4/1"
        self.assertTrue(f.is_stale(url, 30))          # 未取得は stale
        cp = f.cache_path(url)
        cp.write_text("<html>cached</html>", encoding="utf-8")
        self.assertFalse(f.is_stale(url, 30))
        self.assertEqual(f.fetch(url), "<html>cached</html>")            # 通信しない
        self.assertEqual(f.fetch(url, max_age_days=30), "<html>cached</html>")
        old = time.time() - 40 * 86400
        os.utime(cp, (old, old))
        self.assertTrue(f.is_stale(url, 30))
        self.assertAlmostEqual(f.cache_age_days(url), 40, delta=0.1)


if __name__ == "__main__":
    unittest.main()
