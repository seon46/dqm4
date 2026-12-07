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
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, description TEXT, article_id TEXT
);
CREATE TABLE IF NOT EXISTS skills (           -- スキルマスタ
    id INTEGER PRIMARY KEY, name TEXT NOT NULL, article_id TEXT
);
CREATE TABLE IF NOT EXISTS skill_entries (    -- スキルで覚える特技・パッシブ
    skill_id  INTEGER NOT NULL REFERENCES skills(id),
    position  INTEGER NOT NULL,
    sp        INTEGER,
    tokugi_id INTEGER REFERENCES tokugi(id),  -- 能力上昇系などは NULL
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
