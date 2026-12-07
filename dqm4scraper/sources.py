"""取得対象の URL。

- INDEX_URL: 個別ページ1つ。全モンスター分の monsterDatas が埋め込まれているので一覧として使う
- MASTER_URL: ランク別一覧ページ。特性のマスタ(abilityDatas)が埋め込まれている
- SKILL_URL: スキル一覧ページ。全スキル(skillDatas)・全特技(tokugiDatas)のマスタが埋め込まれている
- STAT_CAP_URL / FAMILY_BONUS_URL: ステータス上限の補正ルールの解説ページ
"""
from .fetcher import BASE_URL

INDEX_URL = f"{BASE_URL}/monsters4/575865"   # スライムの個別ページ
MASTER_URL = f"{BASE_URL}/monsters4/563444"  # Gランクのモンスター一覧
STAT_CAP_URL = f"{BASE_URL}/monsters4/575832"    # ステータス上限の上げ方（サイズ/行動回数/性格補正）
FAMILY_BONUS_URL = f"{BASE_URL}/monsters4/575829"  # 系統ボーナスの効果
SKILL_URL = f"{BASE_URL}/monsters4/563426"  # スキル一覧（全スキル・全特技のマスタ）
INDEX_PAGES = [INDEX_URL, MASTER_URL, STAT_CAP_URL, FAMILY_BONUS_URL, SKILL_URL]


def monster_url(article_id: str) -> str:
    return f"{BASE_URL}/monsters4/{article_id}"
