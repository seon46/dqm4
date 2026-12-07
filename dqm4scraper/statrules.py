"""ステータス上限の補正ルールを GameWith の解説ページから読み取る。

- 575832「ステータス上限の上げ方」: サイズ補正 / 行動回数補正 / 性格補正
- 575829「系統ボーナスの効果」 : 系統ごとの対象能力 / 祖父母・バラバラ・両親の補正率 / ランク別プラス値上限

計算式（575829 の記載どおり）:
    ① 基礎値 × 系統ボーナス合算(%) × プラス値 / 100
    ② 基礎値 + ①
    ③ floor(② × サイズ補正 × 行動回数補正)
    ④ ③ + 性格補正 = 個体の能力値上限
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

STATS = ["hp", "mp", "atk", "def", "agi", "wis"]
STAT_LABEL = {"hp": "HP", "mp": "MP", "atk": "攻撃", "def": "守備", "agi": "素早", "wis": "賢さ"}
_LABEL_TO_STAT = {
    "HP": "hp", "MP": "mp",
    "攻": "atk", "攻撃": "atk",
    "守": "def", "守備": "def",
    "早": "agi", "速": "agi", "素早": "agi",
    "賢": "wis", "賢さ": "wis",
}


def norm_tilde(s: str) -> str:
    return re.sub(r"[～〜~]", "〜", s)


def norm_family(s: str) -> str:
    s = s.strip().removesuffix("系")
    return "???" if s in ("？？？", "???") else s


@dataclass
class StatRules:
    size_mult: dict[tuple[str, str], float] = field(default_factory=dict)   # (S/L, stat) -> 倍率
    action_mult: dict[str, float] = field(default_factory=dict)             # 特性名 -> 倍率
    personalities: dict[str, dict[str, int]] = field(default_factory=dict)  # 性格 -> stat -> 補正
    family_targets: dict[str, set[str]] = field(default_factory=dict)       # 系統 -> 対象stat
    rate_grandparent: float = 0.0  # %（1体あたり）
    rate_mixed: float = 0.0        # %（祖父母4体がバラバラのとき全能力）
    rate_parent: float = 0.0       # %（1体あたり）
    plus_cap: dict[str, int] = field(default_factory=dict)                  # ランク -> プラス値上限
    plus_level: list[tuple[int, int, int]] = field(default_factory=list)    # (両親Lv合計の下限, 上限, 加算)
    warnings: list[str] = field(default_factory=list)


def _tables(soup):
    for t in soup.find_all("table"):
        rows = [[c.get_text(" ", strip=True) for c in tr.find_all(["th", "td"])] for tr in t.find_all("tr")]
        if rows:
            yield rows


def _num(s: str) -> float:
    s = s.replace("＋", "+").replace("−", "-").strip()
    if s in ("-", "", "ー"):
        return 0.0
    m = re.search(r"[-+]?\d+(?:\.\d+)?", s)
    if not m:
        raise ValueError(s)
    return float(m.group())


def parse_rules(cap_page_html: str, bonus_page_html: str) -> StatRules:
    from bs4 import BeautifulSoup  # build 時だけ必要（stat.py からは使わない）

    r = StatRules()

    for rows in _tables(BeautifulSoup(cap_page_html, "html.parser")):
        head = rows[0]
        # サイズ補正: | | Sサイズ | Lサイズ
        if len(head) >= 3 and head[1].startswith("S") and head[2].startswith("L"):
            for row in rows[1:]:
                labels = [x.strip() for x in row[0].split("/")]
                stats = [_LABEL_TO_STAT[x] for x in labels if x in _LABEL_TO_STAT]
                if stats and len(stats) == len(labels):
                    for st in stats:
                        r.size_mult[("S", st)] = _num(row[1])
                        r.size_mult[("L", st)] = _num(row[2])
        # 行動回数補正: 行動回数 | ステータス倍率
        elif head[:2] == ["行動回数", "ステータス倍率"]:
            for row in rows[1:]:
                r.action_mult[norm_tilde(row[0])] = _num(row[1])
        # 性格補正: 性格 | HP | MP | ...（数値の表だけ。矢印の表は除外）
        elif head[0] == "性格" and any(re.search(r"\d", c) for row in rows[1:] for c in row[1:]):
            stats = [_LABEL_TO_STAT[h] for h in head[1:]]
            for row in rows[1:]:
                r.personalities[row[0]] = {st: int(_num(v)) for st, v in zip(stats, row[1:])}

    soup = BeautifulSoup(bonus_page_html, "html.parser")
    for rows in _tables(soup):
        head = rows[0]
        if head[0] == "系統" and len(head) == 7 and not r.family_targets:
            stats = [_LABEL_TO_STAT[h] for h in head[1:]]
            for row in rows[1:]:
                r.family_targets[norm_family(row[0])] = {st for st, v in zip(stats, row[1:]) if "◯" in v}
        elif head[:2] == ["ランク", "プラス値の上限"]:
            for row in rows[1:]:
                r.plus_cap[row[0]] = int(_num(row[1]))
        elif head[:2] == ["両親の合計レベル", "ボーナス"]:
            for row in rows[1:]:
                m = re.search(r"(\d+)\s*[〜～~-]\s*(\d+)", row[0])
                if m:
                    r.plus_level.append((int(m.group(1)), int(m.group(2)), int(_num(row[1]))))
    text = soup.get_text("\n")
    for attr, pat in [("rate_grandparent", r"祖父母は1体ごとに\+?([\d.]+)%"),
                      ("rate_parent", r"両親は1体ごとに\+?([\d.]+)%"),
                      ("rate_mixed", r"すべて違う系統なら、?全能力が\+?([\d.]+)%")]:
        m = re.search(pat, text)
        if m:
            setattr(r, attr, float(m.group(1)))
        else:
            r.warnings.append(f"{attr} not found")

    for name, d in [("size_mult", r.size_mult), ("action_mult", r.action_mult),
                    ("personalities", r.personalities), ("family_targets", r.family_targets),
                    ("plus_cap", r.plus_cap), ("plus_level", r.plus_level)]:
        if not d:
            r.warnings.append(f"{name} not found")
    if len(r.size_mult) != 12:
        r.warnings.append(f"size_mult has {len(r.size_mult)} entries (expected 12)")
    return r


def family_bonus_percent(stat: str, parents: list[str], grandparents: list[str],
                         targets: dict[str, set[str]], rate_gp: float, rate_mixed: float,
                         rate_parent: float) -> float:
    """系統ボーナス合算（%、プラス値を掛ける前）。"""
    gp = [norm_family(f) for f in grandparents if f]
    pa = [norm_family(f) for f in parents if f]
    total = sum(rate_gp for f in gp if stat in targets.get(f, ()))
    if len(gp) == 4 and len(set(gp)) == 4:
        total += rate_mixed
    total += sum(rate_parent for f in pa if stat in targets.get(f, ()))
    return total


def calc_cap(base: int, bonus_percent: float, plus: int, size_mult: float,
             action_mult: float, personality: int) -> int:
    """575829 の手順 ①〜④ で個体の能力値上限を計算する。"""
    v = base + base * bonus_percent * plus / 100
    return int(v * size_mult * action_mult + 1e-9) + personality


def child_plus(parent_plus: list[int], level_sum: int, plus_level: list[tuple[int, int, int]],
               rank_cap: int | None) -> tuple[int, bool]:
    """子のプラス値 = 両親の高いほうのプラス値 + 両親のLv合計に応じた加算（ランク上限で頭打ち）。

    戻り値の2つ目は、Lv合計が表の範囲を超えていて加算を表の最大値で代用したとき True。
    """
    add, beyond = 0, False
    for lo, hi, b in plus_level:
        if lo <= level_sum <= hi:
            add = b
    if plus_level and level_sum > max(hi for _, hi, _ in plus_level):
        add, beyond = max(b for _, _, b in plus_level), True
    v = max(parent_plus or [0]) + add
    return (min(v, rank_cap) if rank_cap is not None else v), beyond
