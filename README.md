# dqm4

ドラゴンクエストモンスターズ4（DQM4）の個人用モンスターデータベースを作るためのスクレイパーです。
[GameWith の DQM4 攻略ページ](https://gamewith.jp/monsters4/) から情報を取得し、SQLite に保存します。

## ⚠ データについて

**このリポジトリには取得データを含めていません。データは各自 scraper を実行して取得してください。**

- `data/`（HTML キャッシュ・SQLite）と `*.db` は `.gitignore` で除外しています
- 取得したデータの著作権は各サイトに帰属します。個人利用の範囲で使い、再配布しないでください

## スクレイピングのルール（実装済み）

- 実行時に `robots.txt` を取得・解析し、`Disallow` のパスにはアクセスしません（取得に失敗した場合は全拒否扱い）
- リクエスト間隔は最低 2 秒（`--interval` で長くはできますが短くはできません）
- 取得した HTML は `data/cache/` に保存し、同じページを二度取得しません
- User-Agent に連絡先を入れています。デフォルトはこのリポジトリの URL です。
  自分で動かす場合は自分の連絡先に変えてください：

```bash
export DQM4_SCRAPER_CONTACT="+https://github.com/<あなたのアカウント>/dqm4"
```

## 使い方

```bash
pip install -r requirements.txt
```

```bash
python -m dqm4scraper fetch-index        # 一覧・マスタ・補正ルール・スキル一覧の5ページを取得
```

```bash
python -m dqm4scraper fetch-details --limit 5   # まず数件だけ試す
```

```bash
python -m dqm4scraper fetch-details      # 残り全件（約580ページ・20分強。実行前に確認あり）
```

```bash
python -m dqm4scraper build-db           # キャッシュから data/dqm4.db を作成（通信なし）
```

```bash
python -m dqm4scraper build-app          # DB から data/dqm4.html（アプリ）を作成（通信なし）
```

```bash
python -m dqm4scraper serve              # 同じWi-Fiのスマホから http://<PCのIP>:8000/ で開く（Ctrl+C で終了）
```

```bash
python -m dqm4scraper update --older-than 30   # 30日より古いページと新しいモンスターだけ取り直す（確認あり）
```

```bash
python -m dqm4scraper status             # 取得状況
```

`build-db` はキャッシュだけを読むので、何度実行してもサイトにはアクセスしません。
個別ページが未取得のモンスターも一覧データから登録されます（サイズ・特性の習得Lv・サイズ別耐性・ドロップ・タマゴは空）。

## データの取得元

| データ | 取得元 |
|---|---|
| 全モンスターの名前・系統・ランク・ステータス・耐性・特性/スキルID・入手方法・配合 | 個別ページに埋め込まれた JS データ `window.wmt.monsterDatas` |
| 特性のマスタ | ランク別一覧ページの JS データ `abilityDatas` |
| スキル・特技のマスタ（モンスターが持たない上位スキルを含む全318スキル） | スキル一覧ページの JS データ `skillDatas` / `tokugiDatas` |
| 初期サイズ・特性の習得Lvとサイズ条件・S/L 別耐性・ドロップ・タマゴ・固有/ランダムスキル | 個別ページの HTML |

配合表のツリー表示は別ドメインの JS で描画されるため取得していません。
配合は系統配合・特殊配合・4体配合のレシピ（`recipes` / `recipe_parents`）として保存します。

## DB スキーマ（`data/dqm4.db`）

詳細は [`dqm4scraper/schema.sql`](dqm4scraper/schema.sql)。

- `monsters` — 名前・系統・ランク・初期サイズ・ステータス上限
- `monster_traits` / `traits` — 特性（サイズ条件・習得Lv付き）
- `monster_skills` / `skills` / `skill_entries` / `tokugi` — スキルと習得特技
- `resistances` / `resistance_attributes` — 耐性（`size` は `S` / `L`、個別ページ未取得なら `list`）
- `acquisitions` — 入手方法（スカウト / 系統配合 / 特殊配合 / 4体配合 / タマゴ / その他）
- `recipes` / `recipe_parents` — 配合レシピ（親モンスターID・系統に解決済み）
- `drops` — ドロップアイテム
- `monster_stat_caps` — S/L 別の能力値上限（補正なし・系統ボーナス最大）
- `personalities` / `stat_size_mult` / `stat_action_mult` / `family_bonus_targets` / `family_bonus_rates` / `plus_caps` — 上限計算の補正ルール

### クエリを実行する

`query.py` で SQL を実行して、結果を表で表示できます（DB は読み取り専用で開きます）。

```bash
py query.py "select name, rank from monsters where family='スライム'"
```

```bash
py query.py -f queries/examples.sql
```

```bash
py query.py
```

最後の形は対話モードで、`sql>` に SQL を1行ずつ入力し、空行で終了します。
クエリ例は [`queries/examples.sql`](queries/examples.sql) にあります（Mac/Linux では `py` を `python3` に読み替え）。

### アプリ（data/dqm4.html）

`build-app` で、DB の中身を埋め込んだ HTML ファイル1つのアプリを作ります。
ダブルクリックでブラウザが開き、インターネット接続なしで動きます。スマホに送れば、スマホのブラウザでも使えます。

- **一覧**: 名前（ひらがな可）・系統・ランク・印で絞り込み、能力値で並べ替え。「最大上限」に切り替えると、補正込みの最大値（プラス値＝ランク上限・系統ボーナス最大・S/L・性格）で表示・並べ替え
- **詳しい条件**: 特性、耐性（例: 電撃100以上・Sサイズ）×2、スキル・特技、入手方法で絞り込み
- **詳細**: 特性、スキル（習得特技・消費MP）、S/L 別の耐性、入手方法、このモンスターを親に使う配合
- **上限計算**: サイズ・性格・プラス値・両親と祖父母の系統・スキル（最大3つ、SP指定）を選ぶとその場で再計算。「最終」はスキルの能力上昇込みの値
- **作り方ツリー**: 配合の親をたどって、スカウトできるモンスターまで展開
- **スカウト**: 地方・エリア・時間帯から出現モンスターを逆引き
- **パーティ**: 枠数（Lサイズは2枠）を守って編成し、耐性の一覧と「2体以上が弱点」「誰も軽減できない」属性を表示
- **所持**: ★お気に入り・✔所持の印、ランク別・系統別の達成率、別の端末への引っ越し（文字列のコピー＆貼り付け）
- **比較**: 最大4体を並べて、基礎上限・最大上限・行動回数・耐性・特性・スキルを比較（S/L 切り替え、各行の最大を太字）
- **辞書**: 特性・スキル・特技を検索。特性→持っているモンスター、スキル→覚える特技（SP）・入手条件・進化元/進化先、特技→覚えるスキル
- **プラス値の計算**（詳細画面）: 両親のプラス値とレベルから子のプラス値（ランク上限まで）
- **ゲーム画面との照合**（詳細画面）: ゲームで見た値を入れると、アプリの計算値との差を表示
- **ステータスの手入力**: ステータスが載っていないモンスターは、基礎上限値を入れると計算・一覧・比較に使える
- **育成メモ**: モンスターごとのメモと、上限計算の設定（目標）の保存・呼び出し。一覧の印「メモ・目標あり」で絞り込み

印・パーティ・メモ・手入力ステータス・比較リストはブラウザの中（localStorage）に保存されます。
保存場所は開き方ごとに別です（ファイルを直接開いた場合と `serve` で開いた場合は別扱い）。移すときは「所持」画面の引っ越しを使ってください。

`serve` は `data/dqm4.html` だけを返す小さなサーバーです（他のファイルは 404）。
Windows で初回にファイアウォールの確認が出たら「プライベート ネットワーク」を許可してください。
自分のPCだけで使うなら `--local-only` を付けます。

生成した HTML にはデータが入っているので、コミット・公開しないでください（`data/` に出力されるので通常はコミットされません）。

### ステータス上限を計算する

`stat.py` で、サイズ・行動回数・性格・系統ボーナス・プラス値を反映した能力値上限を計算します。

```bash
py stat.py メタルハンター
```

```bash
py stat.py メタルハンター --size S --seikaku いのちしらず --plus 5 --parents 物質,ドラゴン --grandparents 物質,ドラゴン,悪魔,スライム
```

```bash
py stat.py --list-seikaku
```

- `--plus` を省略するとランクのプラス値上限で計算します
- 計算式は GameWith「[系統ボーナスの効果](https://gamewith.jp/monsters4/575829)」の手順どおりです：
  `floor(基礎値 × (1 + 系統ボーナス合算% × プラス値 / 100) × サイズ補正 × 行動回数補正) + 性格補正`
- スキル・アクセサリー・たねによる上昇は含みません
- 補正値の表は `fetch-index` で取得した解説ページから `build-db` 時に読み取ります（リポジトリには含めていません）
- 全モンスターの S/L 別の上限（補正なし／系統ボーナス理論最大）は `monster_stat_caps` テーブルにあります

### クエリ例

```sql
-- キングスライムを親に使う特殊配合
SELECT m.name, r.raw
FROM recipe_parents p
JOIN recipes r ON r.id = p.recipe_id
JOIN monsters m ON m.id = r.monster_id
WHERE p.parent_monster_id = (SELECT id FROM monsters WHERE name = 'キングスライム');
```

## 既知の制限

- コラボモンスター6体（ファミリナイト、てれびあん、Vジャンキーマ、よくぼうキャット、ギルティバブル、やみつきサタン）は
  GameWith にステータスが載っていないため、`hp`〜`wis` が NULL です。ランク・系統・特性・耐性・スキルは入っています
- コロコロゴンは GameWith 側にステータス・特性・耐性の情報がなく、名前・系統・入手方法のみです
- 特性の `size_label` はページ表記のままです（`Sサイズ` = 基本特性、`L追加` = Lサイズ時に追加）

## テスト

```bash
python -m unittest discover -s tests
```

GitHub Actions でも push ごとに同じテストが動きます（`.github/workflows/test.yml`）。
データを使うテスト（アプリの計算が DB と一致するか）は、`data/` がない CI ではスキップされます。
