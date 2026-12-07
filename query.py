"""data/dqm4.db に SQL を投げて結果を表で表示する。

    py query.py "select name, rank from monsters where family='スライム'"
    py query.py -f queries/examples.sql      # ファイル内の SQL を順に実行
    py query.py                              # 対話モード（空行で終了）
"""
import argparse
import sqlite3
import sys
import unicodedata
from pathlib import Path

DB = Path(__file__).parent / "data" / "dqm4.db"


def width(s: str) -> int:
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in s)


def pad(s: str, w: int) -> str:
    return s + " " * (w - width(s))


def run(con: sqlite3.Connection, sql: str) -> None:
    try:
        cur = con.execute(sql)
    except sqlite3.Error as e:
        print(f"エラー: {e}")
        return
    if cur.description is None:
        return
    heads = [d[0] for d in cur.description]
    rows = [["" if v is None else str(v) for v in r] for r in cur.fetchall()]
    ws = [max([width(h)] + [width(r[i]) for r in rows]) for i, h in enumerate(heads)]
    print(" | ".join(pad(h, w) for h, w in zip(heads, ws)))
    print("-+-".join("-" * w for w in ws))
    for r in rows:
        print(" | ".join(pad(v, w) for v, w in zip(r, ws)))
    print(f"({len(rows)}件)\n")


def main() -> int:
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("sql", nargs="?")
    p.add_argument("-f", "--file")
    p.add_argument("--db", default=str(DB))
    a = p.parse_args()
    if not Path(a.db).exists():
        print(f"{a.db} がありません")
        return 1
    con = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)  # 読み取り専用（空DBを作らない）
    if a.file:
        text = Path(a.file).read_text(encoding="utf-8-sig")
        for stmt in text.split(";"):
            lines = [l for l in stmt.strip().splitlines() if not l.strip().startswith("--")]
            comments = [l.strip()[2:].strip() for l in stmt.strip().splitlines() if l.strip().startswith("--")]
            if lines:
                if comments:
                    print("■ " + " / ".join(comments))
                run(con, "\n".join(lines))
    elif a.sql:
        run(con, a.sql)
    else:
        print("SQL を入力（空行で終了）")
        while (line := input("sql> ").strip()):
            run(con, line)
    return 0


if __name__ == "__main__":
    sys.exit(main())
