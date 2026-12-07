"""取得対象の URL。

- INDEX_URL: 個別ページ1つ。全モンスター分の monsterDatas が埋め込まれているので一覧として使う
- MASTER_URL: ランク別一覧ページ。特性・スキル・特技のマスタ(abilityDatas 等)が埋め込まれている
"""
from .fetcher import BASE_URL

INDEX_URL = f"{BASE_URL}/monsters4/575865"   # スライムの個別ページ
MASTER_URL = f"{BASE_URL}/monsters4/563444"  # Gランクのモンスター一覧


def monster_url(article_id: str) -> str:
    return f"{BASE_URL}/monsters4/{article_id}"
