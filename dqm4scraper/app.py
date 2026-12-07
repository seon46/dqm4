"""data/dqm4.db から、データを埋め込んだ単体 HTML アプリ（data/dqm4.html）を作る。

テンプレート（app_template.html）にはデータを含めず、生成した HTML は data/ に出力するので
コミットされない。
"""
from __future__ import annotations

import json
import sqlite3
from importlib import resources
from pathlib import Path

PLACEHOLDER = "/*__DQM4_DATA__*/null"
STATS = ["hp", "mp", "atk", "def", "agi", "wis"]


def _rows(con, sql, *args):
    return con.execute(sql, args).fetchall()


def export_data(db_path: Path) -> dict:
    con = sqlite3.connect(f"file:{db_path}?mode=ro", uri=True)
    if not _rows(con, "SELECT name FROM sqlite_master WHERE name='monster_stat_caps'"):
        raise SystemExit("DB にステータス上限のデータがありません。build-db をやり直してください")

    by_id: dict[int, dict] = {}
    for (mid, no, name, fam, rank, size, hp, mp, atk, df, agi, wis, boss, col, aid) in _rows(
            con, "SELECT id,no,name,family,rank,initial_size,hp,mp,atk,def,agi,wis,is_boss,is_collab,article_id "
                 "FROM monsters ORDER BY no"):
        by_id[mid] = {
            "id": mid, "no": no, "n": name, "fm": fam, "r": rank or "", "sz": size,
            "st": [hp, mp, atk, df, agi, wis] if hp is not None else None,
            "boss": bool(boss), "col": bool(col), "aid": aid,
            "tr": [], "sk": [], "rs": {}, "acq": [], "rc": [], "dr": [], "act": {},
        }
    for mid, name, label, lv in _rows(con, "SELECT monster_id,name,size_label,level FROM monster_traits ORDER BY monster_id,position"):
        by_id[mid]["tr"].append([name, label, lv])
    for mid, name, kind in _rows(con, "SELECT monster_id,name,kind FROM monster_skills ORDER BY monster_id,position"):
        by_id[mid]["sk"].append([name, kind])
    for mid, size, no, v in _rows(con, "SELECT monster_id,size,attr_no,value FROM resistances ORDER BY monster_id,size,attr_no"):
        by_id[mid]["rs"].setdefault(size, [None] * 19)[no - 1] = v
    for mid, method, detail in _rows(con, "SELECT monster_id,method,detail FROM acquisitions"):
        by_id[mid]["acq"].append([method, detail])
    recipes: dict[int, list] = {}
    for rid, mid, kind in _rows(con, "SELECT id,monster_id,kind FROM recipes ORDER BY id"):
        recipes[rid] = [kind, []]
        by_id[mid]["rc"].append(recipes[rid])
    for rid, name, pid, note in _rows(con, "SELECT recipe_id,name,parent_monster_id,note FROM recipe_parents ORDER BY recipe_id,position"):
        recipes[rid][1].append([name, pid, note])
    for mid, rarity, item in _rows(con, "SELECT monster_id,rarity,item FROM drops"):
        by_id[mid]["dr"].append([rarity, item])
    for mid, size, action in _rows(con, "SELECT DISTINCT monster_id,size,action_trait FROM monster_stat_caps"):
        by_id[mid]["act"][size] = action

    skills = {}
    for sid, name, kana, obtain in _rows(con, "SELECT id,name,kana,obtain FROM skills ORDER BY id"):
        skills[name] = {
            "e": [[sp, n] for sp, n in _rows(con, "SELECT sp,name FROM skill_entries WHERE skill_id=? ORDER BY position", sid)],
            "k": kana, "o": obtain,
        }
    targets: dict[str, list] = {}
    for fam, st in _rows(con, "SELECT family,stat FROM family_bonus_targets"):
        targets.setdefault(fam, []).append(st)
    data = {
        "stats": STATS,
        "monsters": list(by_id.values()),
        "traitDesc": dict(_rows(con, "SELECT name,description FROM traits")),
        "tokugi": {n: {"d": d, "t": t, "mp": mp, "el": el}
                   for n, d, t, mp, el in _rows(con, "SELECT name,description,type,mp,element FROM tokugi")},
        "skills": skills,
        "resistAttrs": [n for _, n in _rows(con, "SELECT no,name FROM resistance_attributes ORDER BY no")],
        "rules": {
            "sizeMult": {f"{sz}:{st}": m for sz, st, m in _rows(con, "SELECT size,stat,mult FROM stat_size_mult")},
            "actionMult": dict(_rows(con, "SELECT trait_name,mult FROM stat_action_mult")),
            "personalities": {n: dict(zip(STATS, v)) for n, *v in
                              _rows(con, "SELECT name,hp,mp,atk,def,agi,wis FROM personalities")},
            "familyTargets": targets,
            "rates": dict(_rows(con, "SELECT kind,percent FROM family_bonus_rates")),
            "plusCaps": dict(_rows(con, "SELECT rank,max_plus FROM plus_caps")),
            "plusLevel": [list(r) for r in _rows(con, "SELECT min_level,max_level,bonus FROM plus_level_bonus ORDER BY min_level")],
        },
        "builtAt": dict(_rows(con, "SELECT key,value FROM meta")).get("built_at"),
    }
    return data


def build_app(db_path: Path, out_path: Path) -> int:
    data = export_data(db_path)
    payload = json.dumps(data, ensure_ascii=False, separators=(",", ":")).replace("</", "<\\/")
    template = resources.files(__package__).joinpath("app_template.html").read_text(encoding="utf-8")
    if template.count(PLACEHOLDER) != 1:
        raise RuntimeError("template placeholder not found")
    html = template.replace(PLACEHOLDER, payload)
    out_path.parent.mkdir(parents=True, exist_ok=True)
    out_path.write_text(html, encoding="utf-8")
    return len(html.encode("utf-8"))
