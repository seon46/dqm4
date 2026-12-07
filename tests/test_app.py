"""生成した HTML アプリの計算が Python 側（monster_stat_caps）と一致するか確かめる。

data/dqm4.db があり、Node.js と playwright が使える環境でだけ実行する（なければ skip）。
"""
import json
import shutil
import sqlite3
import subprocess
import tempfile
import unittest
from pathlib import Path

from dqm4scraper.app import build_app

ROOT = Path(__file__).resolve().parent.parent
DB = ROOT / "data" / "dqm4.db"


class AppConsistencyTest(unittest.TestCase):
    def test_js_matches_python(self):
        if not DB.exists():
            self.skipTest("data/dqm4.db がない")
        if not shutil.which("node"):
            self.skipTest("node がない")
        if subprocess.run(["node", "-e", "require('playwright')"], capture_output=True).returncode:
            self.skipTest("playwright がない")
        with tempfile.TemporaryDirectory() as d:
            html, expected = Path(d) / "app.html", Path(d) / "expected.json"
            build_app(DB, html)
            con = sqlite3.connect(DB)
            rows = con.execute("SELECT monster_id,size,stat,cap_plain,cap_max,max_plus FROM monster_stat_caps").fetchall()
            expected.write_text(json.dumps(rows), encoding="utf-8")
            r = subprocess.run(["node", str(ROOT / "tests" / "app_consistency.js"), str(html), str(expected)],
                               capture_output=True, text=True, timeout=300)
            self.assertEqual(r.returncode, 0, r.stdout + r.stderr)


if __name__ == "__main__":
    unittest.main()
