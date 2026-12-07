"""キャッシュ済み HTML だけから SQLite を作り直す（ネットワークには出ない）。"""
from __future__ import annotations

import datetime as dt
import re
import sqlite3
from importlib import resources
from pathlib import Path

from .detail import parse_detail
from .fetcher import BASE_URL, Fetcher
from .jsdata import extract_wmt
from .sources import INDEX_URL, MASTER_URL, monster_url

# 一覧データ rs の並び（個別ページの attrN.png の N と一致することを確認済み）
RESIST_ATTRS = ["火", "水", "風", "地", "爆発", "氷結", "電撃", "光", "闇", "弱体化",
                "幻惑", "封じ", "MP吸収", "混乱", "眠り", "マヒ", "休み", "毒", "即死"]
ACQ_METHOD = {"スカ": "スカウト", "配合": "系統配合", "特殊": "特殊配合", "4体": "4体配合", "その他": "その他"}
RECIPE_KIND = {"配合": "系統", "特殊": "特殊", "4体": "4体"}
_TAG_RE = re.compile(r"<[^>]+>")
_NOTE_RE = re.compile(r"^(.*?)\s*[(（]([^()（）]*)[)）]$")


def _clean(s: str) -> str:
    return re.sub(r"\s+", " ", _TAG_RE.sub("", s)).strip()


def load_index(fetcher: Fetcher) -> tuple[list[dict], dict]:
    """キャッシュから (monsterDatas, masters) を返す。未取得なら FileNotFoundError。"""
    for url in (INDEX_URL, MASTER_URL):
        if not fetcher.is_cached(url):
            raise FileNotFoundError(f"not cached yet: {url}（先に fetch-index を実行）")
    monsters = extract_wmt(fetcher.fetch(INDEX_URL))["monsterDatas"]
    masters = extract_wmt(fetcher.fetch(MASTER_URL))
    return monsters, masters


def build(db_path: Path, fetcher: Fetcher) -> dict[str, int]:
    monsters, masters = load_index(fetcher)
    db_path.parent.mkdir(parents=True, exist_ok=True)
    tmp = db_path.with_suffix(".db.tmp")
    tmp.unlink(missing_ok=True)
    con = sqlite3.connect(tmp)
    con.executescript(resources.files(__package__).joinpath("schema.sql").read_text(encoding="utf-8"))
    stats = {"monsters": 0, "with_detail": 0, "detail_warnings": 0}

    # --- マスタ ---------------------------------------------------------
    con.executemany("INSERT INTO resistance_attributes VALUES (?,?)",
                    list(enumerate(RESIST_ATTRS, start=1)))
    con.executemany("INSERT INTO traits VALUES (?,?,?,?)",
                    [(int(a["id"]), a["n"], a.get("txt"), a.get("aid")) for a in masters.get("abilityDatas", [])])
    con.executemany("INSERT INTO tokugi VALUES (?,?,?,?)",
                    [(int(t["id"]), t["n"], t.get("txt"), t.get("aid")) for t in masters.get("tokugiDatas", [])])
    tokugi_names = {int(t["id"]): t["n"] for t in masters.get("tokugiDatas", [])}
    trait_ids = {a["n"]: int(a["id"]) for a in masters.get("abilityDatas", [])}
    for s in masters.get("skillDatas", []):
        sid = int(s["id"])
        con.execute("INSERT INTO skills VALUES (?,?,?)", (sid, s["n"], s.get("aid")))
        for pos, e in enumerate(s.get("tgs", [])):
            tid = int(e["id"]) if "id" in e else None
            con.execute("INSERT INTO skill_entries VALUES (?,?,?,?,?)",
                        (sid, pos, e.get("sp"), tid, e.get("n") or tokugi_names.get(tid, f"#{tid}")))
    skill_names = {int(s["id"]): s["n"] for s in masters.get("skillDatas", [])}
    trait_names = {int(a["id"]): a["n"] for a in masters.get("abilityDatas", [])}

    by_name = {m["n"]: int(m["id"]) for m in monsters}

    # --- モンスター -----------------------------------------------------
    for m in monsters:
        mid = int(m["id"])
        aid = m.get("aid")
        url = monster_url(aid) if aid else None
        detail = None
        if url and fetcher.is_cached(url):
            detail = parse_detail(fetcher.fetch(url), aid)
            stats["with_detail"] += 1
            if detail.warnings:
                stats["detail_warnings"] += 1
        con.execute(
            "INSERT INTO monsters VALUES (?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?,?)",
            (mid, m.get("no"), m["n"], m.get("fm"), m.get("r"), detail.initial_size if detail else None,
             m.get("h"), m.get("m"), m.get("a"), m.get("d"), m.get("s"), m.get("w"),
             int(bool(m.get("isboss"))), int(bool(m.get("iscol"))), aid, url, int(detail is not None)),
        )
        stats["monsters"] += 1

        # 特性
        if detail and detail.traits:
            rows = [(t.name, t.size_label, t.level) for t in detail.traits]
        else:
            rows = [(trait_names.get(int(i), f"#{i}"), "初期", None) for i in m.get("ab", [])]
            rows += [(trait_names.get(int(i), f"#{i}"), "L追加", None) for i in m.get("abl", [])]
        for pos, (name, label, lv) in enumerate(rows):
            con.execute("INSERT INTO monster_traits VALUES (?,?,?,?,?,?)",
                        (mid, pos, trait_ids.get(name), name, label, lv))

        # スキル
        uniq = set(detail.unique_skills) if detail else set()
        rnd = set(detail.random_skills) if detail else set()
        for pos, sid in enumerate(m.get("sk", [])):
            name = skill_names.get(int(sid))
            kind = "固有" if name in uniq else "ランダム" if name in rnd else None
            con.execute("INSERT INTO monster_skills VALUES (?,?,?,?,?)", (mid, pos, int(sid), name, kind))

        # 耐性
        if detail and detail.resistances:
            for r in detail.resistances:
                no = r.attr_no or (RESIST_ATTRS.index(r.attribute) + 1 if r.attribute in RESIST_ATTRS else None)
                if no:
                    con.execute("INSERT OR REPLACE INTO resistances VALUES (?,?,?,?)", (mid, r.size, no, r.value))
        else:
            for no, v in enumerate(m.get("rs", []), start=1):
                con.execute("INSERT INTO resistances VALUES (?,?,?,?)", (mid, "list", no, v))

        # 入手方法・配合
        for b in m.get("b", []):
            label = b.get("l", "")
            for t in b.get("t", []):
                text = _clean(t)
                if not text:
                    continue
                con.execute("INSERT INTO acquisitions VALUES (?,?,?)", (mid, ACQ_METHOD.get(label, label), text))
                if label in RECIPE_KIND:
                    cur = con.execute("INSERT INTO recipes (monster_id, kind, raw) VALUES (?,?,?)",
                                      (mid, RECIPE_KIND[label], text))
                    for pos, p in enumerate(x.strip() for x in text.split("×")):
                        note = None
                        nm = _NOTE_RE.match(p)
                        if p not in by_name and nm:
                            p, note = nm.group(1), nm.group(2)
                        fam = p[:-1] if p.endswith("系") and p not in by_name else None
                        con.execute("INSERT INTO recipe_parents VALUES (?,?,?,?,?,?)",
                                    (cur.lastrowid, pos, p, by_name.get(p), fam, note))
        if detail:
            for egg in detail.eggs:
                con.execute("INSERT INTO acquisitions VALUES (?,?,?)", (mid, "タマゴ", egg))
            for rarity, item in detail.drops:
                con.execute("INSERT INTO drops VALUES (?,?,?)", (mid, rarity, item))

    con.executemany("INSERT INTO meta VALUES (?,?)", [
        ("source", BASE_URL + "/monsters4/"),
        ("built_at", dt.datetime.now().isoformat(timespec="seconds")),
    ])
    con.commit()
    con.close()
    tmp.replace(db_path)
    return stats
