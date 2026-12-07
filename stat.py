"""モンスターの能力値上限を計算する（data/dqm4.db だけを使う）。

    py stat.py メタルハンター
    py stat.py メタルハンター --size S --seikaku いのちしらず --plus 5 \
        --parents 物質,ドラゴン --grandparents 物質,ドラゴン,悪魔,スライム
    py stat.py --list-seikaku

計算式（GameWith「系統ボーナスの効果」より）:
    floor( 基礎値 × (1 + 系統ボーナス合算% × プラス値 / 100) × サイズ補正 × 行動回数補正 ) + 性格補正
スキル・アクセサリー・たねによる上昇は含みません。
"""
import argparse
import sqlite3
import sys
import unicodedata
from pathlib import Path

from dqm4scraper.statrules import STAT_LABEL, STATS, calc_cap, family_bonus_percent, norm_family

DB = Path(__file__).parent / "data" / "dqm4.db"


def w(s):
    return sum(2 if unicodedata.east_asian_width(c) in "WF" else 1 for c in str(s))


def table(heads, rows):
    ws = [max(w(h), *(w(r[i]) for r in rows)) for i, h in enumerate(heads)]
    fmt = lambda r: " | ".join(str(v) + " " * (x - w(v)) for v, x in zip(r, ws))
    print(fmt(heads))
    print("-+-".join("-" * x for x in ws))
    for r in rows:
        print(fmt(r))


def split(s):
    return [x for x in (s or "").replace("、", ",").replace("，", ",").split(",") if x.strip()]


def main():
    p = argparse.ArgumentParser(description=__doc__, formatter_class=argparse.RawDescriptionHelpFormatter)
    p.add_argument("name", nargs="?", help="モンスター名")
    p.add_argument("--size", choices=["S", "L"], help="省略時は S と L の両方")
    p.add_argument("--seikaku", default="まじめ", help="性格（既定: まじめ）")
    p.add_argument("--plus", type=int, help="プラス値（省略時はランクの上限）")
    p.add_argument("--parents", help="両親の系統（カンマ区切り2つ）")
    p.add_argument("--grandparents", help="祖父母の系統（カンマ区切り最大4つ）")
    p.add_argument("--list-seikaku", action="store_true", help="性格一覧を表示")
    p.add_argument("--db", default=str(DB))
    a = p.parse_args()

    if not Path(a.db).exists():
        sys.exit(f"{a.db} がありません")
    con = sqlite3.connect(f"file:{a.db}?mode=ro", uri=True)
    if not con.execute("SELECT name FROM sqlite_master WHERE name='monster_stat_caps'").fetchone():
        sys.exit("DB にステータス上限のデータがありません。新しい dqm4.db に差し替えてください")

    if a.list_seikaku:
        rows = con.execute("SELECT name, hp, mp, atk, def, agi, wis FROM personalities").fetchall()
        table(["性格"] + [STAT_LABEL[s] for s in STATS], [[r[0]] + [f"{v:+d}" if v else "-" for v in r[1:]] for r in rows])
        return
    if not a.name:
        p.error("モンスター名を指定してください")

    m = con.execute("SELECT id, name, family, rank, initial_size, hp FROM monsters WHERE name=?", (a.name,)).fetchone()
    if not m:
        cands = [r[0] for r in con.execute("SELECT name FROM monsters WHERE name LIKE ? LIMIT 10", (f"%{a.name}%",))]
        sys.exit(f"「{a.name}」が見つかりません" + (f"。候補: {', '.join(cands)}" if cands else ""))
    mid, name, family, rank, init_size, hp = m
    if hp is None:
        sys.exit(f"{name} はステータスのデータがありません（取得元に記載なし）")

    pers = con.execute("SELECT hp, mp, atk, def, agi, wis FROM personalities WHERE name=?", (a.seikaku,)).fetchone()
    if not pers:
        sys.exit(f"性格「{a.seikaku}」がありません（--list-seikaku で一覧）")
    pers = dict(zip(STATS, pers))
    max_plus = con.execute("SELECT max_plus FROM plus_caps WHERE rank=?", (rank,)).fetchone()
    max_plus = max_plus[0] if max_plus else 0
    plus = max_plus if a.plus is None else a.plus
    if plus > max_plus:
        print(f"注意: {rank}ランクのプラス値上限は +{max_plus} です")

    targets = {}
    for f, st in con.execute("SELECT family, stat FROM family_bonus_targets"):
        targets.setdefault(f, set()).add(st)
    rates = dict(con.execute("SELECT kind, percent FROM family_bonus_rates"))
    parents, gps = split(a.parents), split(a.grandparents)
    for f in parents + gps:
        if norm_family(f) not in targets:
            sys.exit(f"系統「{f}」が不明です（{', '.join(targets)}）")
    if len(parents) > 2 or len(gps) > 4:
        sys.exit("両親は2つまで、祖父母は4つまでです")

    print(f"{name}（{family}系 {rank}ランク 初期サイズ{init_size}）")
    print(f"性格: {a.seikaku} / プラス値: +{plus} / 両親: {'・'.join(parents) or 'なし'} / 祖父母: {'・'.join(gps) or 'なし'}")
    sizes = [a.size] if a.size else ["S", "L"]
    for size in sizes:
        caps = {st: r for st, *r in con.execute(
            "SELECT stat, base, action_trait, size_mult, action_mult FROM monster_stat_caps "
            "WHERE monster_id=? AND size=?", (mid, size))}
        action = next(iter(caps.values()))[1] or "1回行動"
        print(f"\n■ {size}サイズ（行動回数: {action}）")
        rows = []
        for st in STATS:
            base, _, smult, amult = caps[st]
            bonus = family_bonus_percent(st, parents, gps, targets, rates["祖父母"], rates["バラバラ"], rates["両親"])
            plain = calc_cap(base, 0, 0, smult, amult, 0)
            cap = calc_cap(base, bonus, plus, smult, amult, pers[st])
            rows.append([STAT_LABEL[st], base, f"×{smult:g}×{amult:g}", f"{bonus:g}%", f"{pers[st]:+d}" if pers[st] else "-",
                         cap, f"{cap - plain:+d}" if cap != plain else "±0"])
        table(["能力", "基礎", "サイズ×行動", "系統B", "性格", "上限", "家系+性格"], rows)


if __name__ == "__main__":
    main()
