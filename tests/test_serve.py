import tempfile
import threading
import unittest
import urllib.error
import urllib.request
from http.server import ThreadingHTTPServer
from pathlib import Path

from dqm4scraper.serve import make_handler


class ServeTest(unittest.TestCase):
    def setUp(self):
        d = Path(tempfile.mkdtemp())
        (d / "app.html").write_text("<!DOCTYPE html><p>ok</p>", encoding="utf-8")
        (d / "secret.db").write_text("secret", encoding="utf-8")
        self.httpd = ThreadingHTTPServer(("127.0.0.1", 0), make_handler(d / "app.html"))
        threading.Thread(target=self.httpd.serve_forever, daemon=True).start()
        self.base = f"http://127.0.0.1:{self.httpd.server_address[1]}"
        self.opener = urllib.request.build_opener(urllib.request.ProxyHandler({}))

    def tearDown(self):
        self.httpd.shutdown()
        self.httpd.server_close()

    def test_serves_only_the_app(self):
        with self.opener.open(self.base + "/") as r:
            self.assertEqual(r.status, 200)
            self.assertIn(b"ok", r.read())
        for path in ("/secret.db", "/../secret.db", "/data/dqm4.db"):
            with self.assertRaises(urllib.error.HTTPError) as cm:
                self.opener.open(self.base + path)
            self.assertEqual(cm.exception.code, 404)


if __name__ == "__main__":
    unittest.main()
