"""使い方:

    python -m dqm4scraper fetch-index            # 一覧・マスタ・補正ルール (4ページ) を取得
    python -m dqm4scraper fetch-details --limit 5  # 個別ページを5件だけ取得
    python -m dqm4scraper fetch-details          # 未取得の個別ページを全部取得（確認あり）
    python -m dqm4scraper update --older-than 30 # 30日より古いページだけ取り直す（確認あり）
    python -m dqm4scraper build-db               # キャッシュから data/dqm4.db を作成
    python -m dqm4scraper build-app              # DB から data/dqm4.html を作成
    python -m dqm4scraper serve                  # スマホ（同じ Wi-Fi）から開けるように配信
    python -m dqm4scraper status                 # 取得状況
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .app import build_app
from .build import build, load_index
from .serve import serve
from .fetcher import DATA_DIR, MIN_INTERVAL, USER_AGENT, DisallowedByRobots, Fetcher
from .sources import INDEX_PAGES, monster_url

DB_PATH = DATA_DIR / "dqm4.db"
APP_PATH = DATA_DIR / "dqm4.html"


def _detail_urls(fetcher: Fetcher) -> list[str]:
    monsters, _ = load_index(fetcher)
    seen, urls = set(), []
    for m in monsters:
        aid = m.get("aid")
        if aid and aid not in seen:
            seen.add(aid)
            urls.append(monster_url(aid))
    return urls


def cmd_fetch_index(fetcher: Fetcher, args) -> int:
    for url in INDEX_PAGES:
        state = "cached" if fetcher.is_cached(url) else "fetch"
        fetcher.fetch(url)
        print(f"[{state}] {url}")
    return 0


def cmd_fetch_details(fetcher: Fetcher, args) -> int:
    todo = [u for u in _detail_urls(fetcher) if not fetcher.is_cached(u)]
    if args.limit is not None:
        todo = todo[: args.limit]
    if not todo:
        print("未取得の個別ページはありません")
        return 0
    print(f"User-Agent: {USER_AGENT}")
    if not _confirm(args, len(todo), fetcher):
        print("中止しました")
        return 1
    failed = 0
    for i, url in enumerate(todo, 1):
        try:
            fetcher.fetch(url)
            print(f"[{i}/{len(todo)}] ok {url}")
        except DisallowedByRobots:
            print(f"[{i}/{len(todo)}] skip (robots.txt) {url}")
        except Exception as e:  # noqa: BLE001 - 1件の失敗で全体を止めない
            failed += 1
            print(f"[{i}/{len(todo)}] error {url}: {e}", file=sys.stderr)
            if failed >= 5:
                print("エラーが5件に達したので中止します", file=sys.stderr)
                return 1
    return 0 if failed == 0 else 1


def cmd_update(fetcher: Fetcher, args) -> int:
    """古くなったページだけ取り直す。一覧ページを先に更新し、新しく増えたモンスターも取得する。"""
    days = args.older_than
    stale_index = [u for u in INDEX_PAGES if fetcher.is_stale(u, days)]
    print(f"{days:g}日より古いページを取り直します。一覧・ルールのページ: {len(stale_index)} 件")
    if stale_index and not _confirm(args, len(stale_index), fetcher):
        return 1
    for url in stale_index:
        fetcher.fetch(url, max_age_days=days)
        print(f"[updated] {url}")
    todo = [u for u in _detail_urls(fetcher) if fetcher.is_stale(u, days)]
    if args.limit is not None:
        todo = todo[: args.limit]
    new = sum(not fetcher.is_cached(u) for u in todo)
    print(f"個別ページ: {len(todo)} 件（うち新規 {new} 件）")
    if not todo:
        print("更新が必要なページはありません。build-db と build-app を実行すると反映されます")
        return 0
    if not _confirm(args, len(todo), fetcher):
        return 1
    failed = 0
    for i, url in enumerate(todo, 1):
        try:
            fetcher.fetch(url, max_age_days=days)
            print(f"[{i}/{len(todo)}] ok {url}")
        except DisallowedByRobots:
            print(f"[{i}/{len(todo)}] skip (robots.txt) {url}")
        except Exception as e:  # noqa: BLE001
            failed += 1
            print(f"[{i}/{len(todo)}] error {url}: {e}", file=sys.stderr)
            if failed >= 5:
                print("エラーが5件に達したので中止します（取得済みの分は保存されています）", file=sys.stderr)
                return 1
    print("完了。build-db と build-app を実行すると反映されます")
    return 0 if failed == 0 else 1


def _confirm(args, n: int, fetcher: Fetcher) -> bool:
    print(f"{n} ページを取得します（{fetcher.min_interval:.0f}秒間隔, 約{n * fetcher.min_interval / 60:.0f}分以上）")
    if args.yes:
        return True
    try:
        return input("続行しますか？ [y/N] ").strip().lower() == "y"
    except EOFError:
        print("\n入力がないため中止しました（確認なしで実行するなら --yes）")
        return False


def cmd_build_db(fetcher: Fetcher, args) -> int:
    stats = build(Path(args.db), fetcher)
    print(f"wrote {args.db}: {stats}")
    return 0


def cmd_build_app(fetcher, args) -> int:
    size = build_app(Path(args.db), Path(args.out))
    print(f"wrote {args.out} ({size / 1e6:.1f} MB) — ダブルクリックでブラウザが開きます")
    return 0


def cmd_serve(fetcher, args) -> int:
    serve(Path(args.html), "127.0.0.1" if args.local_only else "0.0.0.0", args.port)
    return 0


def cmd_status(fetcher: Fetcher, args) -> int:
    for url in INDEX_PAGES:
        print(f"{'cached ' if fetcher.is_cached(url) else 'missing'} {url}")
    try:
        urls = _detail_urls(fetcher)
    except FileNotFoundError as e:
        print(e)
        return 0
    done = sum(fetcher.is_cached(u) for u in urls)
    print(f"個別ページ: {done}/{len(urls)} 取得済み")
    return 0


def main(argv: list[str] | None = None) -> int:
    p = argparse.ArgumentParser(prog="dqm4scraper", description=__doc__,
                                formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("--interval", type=float, default=MIN_INTERVAL,
                   help=f"リクエスト間隔（秒, {MIN_INTERVAL}以上）")
    sub = p.add_subparsers(dest="cmd", required=True)
    sub.add_parser("fetch-index", help="一覧・マスタページを取得")
    fd = sub.add_parser("fetch-details", help="モンスター個別ページを取得")
    fd.add_argument("--limit", type=int, help="取得する最大件数")
    fd.add_argument("-y", "--yes", action="store_true", help="確認せずに実行")
    up = sub.add_parser("update", help="古くなったページだけ取り直す（新しいモンスターも取得）")
    up.add_argument("--older-than", type=float, default=30, help="この日数より古いページを取り直す（既定: 30）")
    up.add_argument("--limit", type=int, help="個別ページの最大件数")
    up.add_argument("-y", "--yes", action="store_true", help="確認せずに実行")
    bd = sub.add_parser("build-db", help="キャッシュから SQLite を作成（通信なし）")
    bd.add_argument("--db", default=str(DB_PATH))
    ba = sub.add_parser("build-app", help="DB から単体 HTML アプリを作成（通信なし）")
    ba.add_argument("--db", default=str(DB_PATH))
    ba.add_argument("--out", default=str(APP_PATH))
    sv = sub.add_parser("serve", help="dqm4.html を同じ Wi-Fi のスマホから開けるように配信")
    sv.add_argument("--port", type=int, default=8000)
    sv.add_argument("--html", default=str(APP_PATH))
    sv.add_argument("--local-only", action="store_true", help="この PC からだけ開けるようにする")
    sub.add_parser("status", help="取得状況を表示")
    args = p.parse_args(argv)

    fetcher = None if args.cmd in ("serve", "build-app") else Fetcher(min_interval=args.interval)
    handler = {"fetch-index": cmd_fetch_index, "fetch-details": cmd_fetch_details,
               "update": cmd_update, "build-db": cmd_build_db, "build-app": cmd_build_app, "serve": cmd_serve, "status": cmd_status}[args.cmd]
    return handler(fetcher, args)


if __name__ == "__main__":
    sys.exit(main())
