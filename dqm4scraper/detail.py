"""モンスター個別ページ（例: https://gamewith.jp/monsters4/575865）の HTML パーサー。

monsterDatas に含まれない情報（初期サイズ、特性の習得Lv・サイズ条件、サイズ別耐性、
ドロップ、タマゴ、スキル区分）を取り出す。見つからない項目は空で返し、例外にしない。
"""
from __future__ import annotations

import re
from dataclasses import dataclass, field

from bs4 import BeautifulSoup, Tag

_AID_RE = re.compile(r"/monsters4/(\d+)")
_SIZE_RE = re.compile(r"初期サイズ\s*([A-Za-z]+)")
_LV_RE = re.compile(r"Lv\s*(\d+)")
_ATTR_IMG_RE = re.compile(r"attr(\d+)\.png")


@dataclass
class Trait:
    name: str
    article_id: str | None
    size_label: str | None  # 例: "Sサイズ", "L追加"
    level: int | None
    description: str


@dataclass
class Resistance:
    size: str  # タブ名から "S" / "L" など
    attr_no: int | None  # 画像 attrN.png の N（monsterDatas.rs の並び順と一致）
    attribute: str
    value: int


@dataclass
class Detail:
    article_id: str
    title: str = ""
    name: str = ""
    family: str = ""
    rank: str = ""
    initial_size: str | None = None
    traits: list[Trait] = field(default_factory=list)
    resistances: list[Resistance] = field(default_factory=list)
    drops: list[tuple[str, str]] = field(default_factory=list)  # (ノーマル/レア, アイテム名)
    scout: list[str] = field(default_factory=list)
    eggs: list[str] = field(default_factory=list)
    unique_skills: list[str] = field(default_factory=list)
    random_skills: list[str] = field(default_factory=list)
    warnings: list[str] = field(default_factory=list)


def _text(el: Tag | None) -> str:
    return el.get_text(" ", strip=True) if el else ""


def _heading(soup: BeautifulSoup, pattern: str) -> Tag | None:
    rx = re.compile(pattern)
    for h in soup.find_all(["h2", "h3"]):
        if rx.search(h.get_text(strip=True)):
            return h
    return None


def _section(h: Tag | None) -> list[Tag]:
    """見出し h の直後から次の h2/h3 までの要素。"""
    out: list[Tag] = []
    if h is None:
        return out
    for el in h.next_siblings:
        if isinstance(el, Tag):
            if el.name in ("h2", "h3"):
                break
            out.append(el)
    return out


def _split_hr(td: Tag) -> list[str]:
    """<hr> / <br> 区切りのセルを項目のリストにする。"""
    parts, buf = [], []
    for node in td.children:
        if isinstance(node, Tag) and node.name in ("hr", "br"):
            parts.append("".join(buf))
            buf = []
        else:
            buf.append(node.get_text(" ", strip=True) if isinstance(node, Tag) else str(node))
    parts.append("".join(buf))
    return [re.sub(r"\s+", " ", p).strip() for p in parts if p.strip()]


def _section_table_rows(soup: BeautifulSoup, heading: str) -> dict[str, Tag]:
    rows: dict[str, Tag] = {}
    for el in _section(_heading(soup, heading)):
        tables = [el] if el.name == "table" else el.find_all("table")
        for t in tables:
            for tr in t.find_all("tr"):
                th, td = tr.find("th"), tr.find("td")
                if th and td:
                    rows[th.get_text(strip=True)] = td
    return rows


def parse_detail(html: str, article_id: str) -> Detail:
    soup = BeautifulSoup(html, "html.parser")
    for ns in soup.find_all("noscript"):
        ns.decompose()
    d = Detail(article_id=article_id, title=_text(soup.title))

    # --- 基本情報 -------------------------------------------------------
    info = soup.select_one(".dqm4-info-table")
    if info:
        d.name = _text(info.select_one("._name"))
        for a in info.select("._type a"):
            t = a.get_text(strip=True)
            if t.endswith("ランク"):
                d.rank = t[: -len("ランク")]
            elif t.endswith("系"):
                d.family = t[:-1]
    else:
        d.warnings.append("info table not found")

    # --- 特性・初期サイズ -----------------------------------------------
    h = _heading(soup, r"^特性")
    if h:
        m = _SIZE_RE.search(h.get_text(strip=True))
        d.initial_size = m.group(1) if m else None
    lst = soup.select_one(".dqm4-ability-list")
    if lst:
        for li in lst.select("li"):
            head = li.select_one("._head")
            a = head.find("a") if head else None
            name = a.get_text(strip=True) if a else _text(head)
            aid = None
            if a and a.get("href"):
                m = _AID_RE.search(a["href"])
                aid = m.group(1) if m else None
            right = li.select_one("._float-right")
            size_label = level = None
            if right:
                lv_el = right.select_one("._level")
                spans = [s.get_text(strip=True) for s in right.find_all("span") if s is not lv_el]
                size_label = spans[0] if spans else None
                m = _LV_RE.search(_text(lv_el))
                level = int(m.group(1)) if m else None
            d.traits.append(Trait(name, aid, size_label, level, _text(li.select_one("._text"))))
    else:
        d.warnings.append("trait list not found")

    # --- 耐性（サイズ別タブ） -------------------------------------------
    blocks = soup.select(".dqm4-week-and-resist")
    tab_names: list[str] = []
    wrap = blocks[0].find_parent(class_="js-nav-tabs-wrap") if blocks else None
    if wrap:
        tab_names = [b.get_text(strip=True) for b in wrap.select(".article_tab__buttons__button")]
    for i, block in enumerate(blocks):
        size = tab_names[i] if i < len(tab_names) else f"#{i}"
        size = size.replace("サイズ", "")
        for grp in block.find_all("div", recursive=False):
            label = grp.find("span")
            num = label.find("div") if label else None
            try:
                value = int(_text(num))
            except ValueError:
                d.warnings.append(f"bad resist value {_text(num)!r}")
                continue
            for att in grp.select("._att"):
                img = att.find("img")
                m = _ATTR_IMG_RE.search((img.get("src", "") + " " + img.get("data-original", "")) if img else "")
                d.resistances.append(
                    Resistance(size, int(m.group(1)) if m else None, att.get_text(strip=True), value)
                )
    if not blocks:
        d.warnings.append("resistance block not found")

    # --- ドロップ -------------------------------------------------------
    drop_td = soup.select_one(".dqm4-drop-table td")
    if drop_td:
        rarity = ""
        for node in drop_td.children:
            if not isinstance(node, Tag):
                continue
            cls = " ".join(node.get("class") or [])
            if "wd-txt-label" in cls:
                rarity = node.get_text(strip=True)
            elif node.name in ("a", "span") and node.get_text(strip=True):
                d.drops.append((rarity, node.get_text(strip=True)))

    # --- 入手方法 -------------------------------------------------------
    for td in _section_table_rows(soup, r"^スカウトで入手").values():
        d.scout.extend(_split_hr(td))
    for td in _section_table_rows(soup, r"^タマゴから入手").values():
        d.eggs.extend(_split_hr(td))

    # --- スキル ---------------------------------------------------------
    rows = _section_table_rows(soup, r"^固有スキル")
    if "固有スキル" in rows:
        d.unique_skills = _split_hr(rows["固有スキル"])
    if "ランダムスキル" in rows:
        d.random_skills = _split_hr(rows["ランダムスキル"])
    return d
