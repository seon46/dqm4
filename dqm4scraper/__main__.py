"""使い方:

    python -m dqm4scraper fetch-index            # 一覧・マスタ (2ページ) を取得
    python -m dqm4scraper fetch-details --limit 5  # 個別ページを5件だけ取得
    python -m dqm4scraper fetch-details          # 未取得の個別ページを全部取得（確認あり）
    python -m dqm4scraper build-db               # キャッシュから data/dqm4.db を作成
    python -m dqm4scraper status                 # 取得状況
"""
from __future__ import annotations

import argparse
import sys
from pathlib import Path

from .build import build, load_index
from .fetcher import DATA_DIR, MIN_INTERVAL, USER_AGENT, DisallowedByRobots, Fetcher
from .sources import INDEX_URL, MASTER_URL, monster_url

DB_PATH = DATA_DIR / "dqm4.db"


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
    for url in (INDEX_URL, MASTER_URL):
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
    minutes = len(todo) * fetcher.min_interval / 60
    print(f"{len(todo)} ページを取得します（{fetcher.min_interval:.0f}秒間隔, 約{minutes:.0f}分以上）")
    print(f"User-Agent: {USER_AGENT}")
    if not args.yes:
        if input("続行しますか？ [y/N] ").strip().lower() != "y":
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


def cmd_build_db(fetcher: Fetcher, args) -> int:
    stats = build(Path(args.db), fetcher)
    print(f"wrote {args.db}: {stats}")
    return 0


def cmd_status(fetcher: Fetcher, args) -> int:
    for url in (INDEX_URL, MASTER_URL):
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
    bd = sub.add_parser("build-db", help="キャッシュから SQLite を作成（通信なし）")
    bd.add_argument("--db", default=str(DB_PATH))
    sub.add_parser("status", help="取得状況を表示")
    args = p.parse_args(argv)

    fetcher = Fetcher(min_interval=args.interval)
    handler = {"fetch-index": cmd_fetch_index, "fetch-details": cmd_fetch_details,
               "build-db": cmd_build_db, "status": cmd_status}[args.cmd]
    return handler(fetcher, args)


if __name__ == "__main__":
    sys.exit(main())
