-- DQM4 モンスターDB スキーマ（data/dqm4.db）
-- id は GameWith 内部のモンスターID / 特性ID / スキルID / 特技ID

CREATE TABLE IF NOT EXISTS monsters (
    id            INTEGER PRIMARY KEY,
    no            INTEGER,              -- 図鑑No
    name          TEXT NOT NULL,
    family        TEXT,                 -- 系統（スライム, ドラゴン, ... , ???）
    rank          TEXT,                 -- G,F,E,D,C,B,A,S,X
    initial_size  TEXT,                 -- 初期サイズ（個別ページ由来。未取得なら NULL）
    hp INTEGER, mp INTEGER, atk INTEGER, def INTEGER, agi INTEGER, wis INTEGER,  -- 基礎上限値
    is_boss       INTEGER NOT NULL DEFAULT 0,
    is_collab     INTEGER NOT NULL DEFAULT 0,
    article_id    TEXT,
    url           TEXT,
    has_detail    INTEGER NOT NULL DEFAULT 0  -- 個別ページを解析済みか
);
CREATE INDEX IF NOT EXISTS idx_monsters_name ON monsters(name);

CREATE TABLE IF NOT EXISTS traits (           -- 特性マスタ
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, description TEXT, article_id TEXT
);
CREATE TABLE IF NOT EXISTS monster_traits (
    monster_id INTEGER NOT NULL REFERENCES monsters(id),
    position   INTEGER NOT NULL,
    trait_id   INTEGER REFERENCES traits(id),
    name       TEXT NOT NULL,
    size_label TEXT,                    -- ページ表記のまま。'Sサイズ'=基本特性, 'L追加'=Lサイズ時に追加
                                        -- （初期サイズLのモンスターでも表記は同じ）
    level      INTEGER,                 -- 習得Lv
    PRIMARY KEY (monster_id, position)
);

CREATE TABLE IF NOT EXISTS tokugi (           -- 特技マスタ
    id TEXT PRIMARY KEY,                -- 'a1' = 特技, 't202' = パッシブ（取得元の表記のまま）
    name TEXT NOT NULL, description TEXT, article_id TEXT,
    type TEXT,                          -- 攻撃 / 回復 / 補助 / ''
    mp INTEGER,                         -- 消費MP
    element TEXT                        -- 属性
);
CREATE TABLE IF NOT EXISTS skills (           -- スキルマスタ（モンスターが持たない上位スキルも含む）
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, article_id TEXT,
    kana TEXT,
    obtain TEXT                         -- 入手条件の説明（取得元にあるもののみ）
);
CREATE TABLE IF NOT EXISTS skill_entries (    -- スキルで覚える特技・パッシブ
    skill_id  INTEGER NOT NULL REFERENCES skills(id),
    position  INTEGER NOT NULL,
    sp        INTEGER,
    tokugi_id TEXT REFERENCES tokugi(id),     -- 能力上昇系などは NULL
    name      TEXT NOT NULL,
    PRIMARY KEY (skill_id, position)
);
CREATE TABLE IF NOT EXISTS monster_skills (
    monster_id INTEGER NOT NULL REFERENCES monsters(id),
    position   INTEGER NOT NULL,
    skill_id   INTEGER REFERENCES skills(id),
    name       TEXT,
    kind       TEXT,                    -- '固有' / 'ランダム' / NULL(個別ページ未取得)
    PRIMARY KEY (monster_id, position)
);

CREATE TABLE IF NOT EXISTS resistance_attributes (
    no INTEGER PRIMARY KEY,             -- 1..19（一覧データ rs の並び順）
    name TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS resistances (
    monster_id INTEGER NOT NULL REFERENCES monsters(id),
    size       TEXT NOT NULL,           -- 'S','L'（個別ページのタブ）/ 'list'（一覧データのみ）
    attr_no    INTEGER NOT NULL REFERENCES resistance_attributes(no),
    value      INTEGER NOT NULL,        -- -75,-25,0,25,50,75,100(無効),125(吸収)
    PRIMARY KEY (monster_id, size, attr_no)
);

CREATE TABLE IF NOT EXISTS acquisitions (     -- 入手方法
    monster_id INTEGER NOT NULL REFERENCES monsters(id),
    method     TEXT NOT NULL,           -- スカウト/系統配合/特殊配合/4体配合/タマゴ/その他
    detail     TEXT
);
CREATE INDEX IF NOT EXISTS idx_acq_monster ON acquisitions(monster_id);

CREATE TABLE IF NOT EXISTS recipes (          -- 配合
    id         INTEGER PRIMARY KEY AUTOINCREMENT,
    monster_id INTEGER NOT NULL REFERENCES monsters(id),
    kind       TEXT NOT NULL,           -- '系統' / '特殊' / '4体'
    raw        TEXT NOT NULL
);
CREATE TABLE IF NOT EXISTS recipe_parents (
    recipe_id         INTEGER NOT NULL REFERENCES recipes(id),
    position          INTEGER NOT NULL,
    name              TEXT NOT NULL,    -- 'スライム系' や 'キングスライム'（注記は note へ）
    parent_monster_id INTEGER REFERENCES monsters(id),
    parent_family     TEXT,
    note              TEXT,             -- 例: '配合後+3必要'
    PRIMARY KEY (recipe_id, position)
);
CREATE INDEX IF NOT EXISTS idx_recipe_parent ON recipe_parents(parent_monster_id);

CREATE TABLE IF NOT EXISTS drops (
    monster_id INTEGER NOT NULL REFERENCES monsters(id),
    rarity     TEXT,                    -- 'ノーマル' / 'レア'
    item       TEXT NOT NULL
);

CREATE TABLE IF NOT EXISTS meta (key TEXT PRIMARY KEY, value TEXT);

-- ===== ステータス上限の補正ルール（575832 / 575829 のページから読み取り） =====
CREATE TABLE IF NOT EXISTS stat_size_mult (size TEXT, stat TEXT, mult REAL, PRIMARY KEY (size, stat));
CREATE TABLE IF NOT EXISTS stat_action_mult (trait_name TEXT PRIMARY KEY, mult REAL);
CREATE TABLE IF NOT EXISTS personalities (
    name TEXT PRIMARY KEY, hp INTEGER, mp INTEGER, atk INTEGER, def INTEGER, agi INTEGER, wis INTEGER
);
CREATE TABLE IF NOT EXISTS family_bonus_targets (family TEXT, stat TEXT, PRIMARY KEY (family, stat));
CREATE TABLE IF NOT EXISTS family_bonus_rates (kind TEXT PRIMARY KEY, percent REAL);  -- 祖父母/バラバラ/両親
CREATE TABLE IF NOT EXISTS plus_caps (rank TEXT PRIMARY KEY, max_plus INTEGER);
CREATE TABLE IF NOT EXISTS plus_level_bonus (min_level INTEGER, max_level INTEGER, bonus INTEGER);  -- 両親のLv合計 → 子のプラス値加算

-- モンスター × サイズ × 能力 の上限（性格まじめ・スキル/アクセサリー抜き）
CREATE TABLE IF NOT EXISTS monster_stat_caps (
    monster_id   INTEGER NOT NULL REFERENCES monsters(id),
    size         TEXT NOT NULL,        -- 'S' / 'L'
    stat         TEXT NOT NULL,        -- hp, mp, atk, def, agi, wis
    base         INTEGER NOT NULL,     -- 基礎上限値
    action_trait TEXT,                 -- そのサイズで有効な行動回数特性（なければ NULL = 1回行動）
    size_mult    REAL NOT NULL,
    action_mult  REAL NOT NULL,
    cap_plain    INTEGER NOT NULL,     -- 系統ボーナスなし
    max_plus     INTEGER,              -- ランクのプラス値上限
    bonus_max_percent REAL,            -- 系統ボーナス合算の理論最大(%)
    cap_max      INTEGER,              -- 系統ボーナス最大 × プラス値上限
    PRIMARY KEY (monster_id, size, stat)
);
