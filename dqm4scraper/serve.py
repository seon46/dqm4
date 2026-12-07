"""data/dqm4.html だけを配信する簡易サーバー（同じ Wi-Fi のスマホから開くため）。

- 配信するのは dqm4.html の1ファイルだけ。キャッシュや DB には一切アクセスさせない
- 外部（インターネット）には公開しない前提。ルーターの外からは届かない家庭内 LAN で使うこと
"""
from __future__ import annotations

import socket
from http.server import BaseHTTPRequestHandler, ThreadingHTTPServer
from pathlib import Path


def lan_ip() -> str:
    """この PC の LAN 側 IP を推定する（実際にはパケットを送らない）。"""
    s = socket.socket(socket.AF_INET, socket.SOCK_DGRAM)
    try:
        s.connect(("10.255.255.255", 1))
        return s.getsockname()[0]
    except OSError:
        return "127.0.0.1"
    finally:
        s.close()


def make_handler(html_path: Path):
    class Handler(BaseHTTPRequestHandler):
        def do_GET(self):  # noqa: N802
            if self.path.split("?")[0] not in ("/", "/index.html", "/dqm4.html"):
                self.send_error(404)
                return
            body = html_path.read_bytes()  # 作り直した HTML をすぐ反映するため毎回読む
            self.send_response(200)
            self.send_header("Content-Type", "text/html; charset=utf-8")
            self.send_header("Content-Length", str(len(body)))
            self.send_header("Cache-Control", "no-cache")
            self.end_headers()
            self.wfile.write(body)

        def log_message(self, fmt, *args):
            print(f"[{self.address_string()}] {fmt % args}")

    return Handler


def serve(html_path: Path, host: str, port: int) -> None:
    if not html_path.exists():
        raise SystemExit(f"{html_path} がありません。先に build-app を実行してください")
    httpd = ThreadingHTTPServer((host, port), make_handler(html_path))
    print(f"配信中: {html_path}")
    if host in ("0.0.0.0", ""):
        print(f"  スマホ（同じ Wi-Fi）から:  http://{lan_ip()}:{port}/")
    print(f"  この PC から:             http://localhost:{port}/")
    print("終了するには Ctrl+C")
    try:
        httpd.serve_forever()
    except KeyboardInterrupt:
        print("\n終了しました")
    finally:
        httpd.server_close()
