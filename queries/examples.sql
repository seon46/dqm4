-- スライム系のモンスター（図鑑順）
SELECT no, name, rank, initial_size FROM monsters WHERE family = 'スライム' ORDER BY no LIMIT 10;

-- 素早さが高いモンスター TOP10
SELECT name, family, rank, agi FROM monsters ORDER BY agi DESC LIMIT 10;

-- キングスライムを親に使う配合
SELECT m.name AS できるモンスター, r.raw AS 配合
FROM recipe_parents p
JOIN recipes r ON r.id = p.recipe_id
JOIN monsters m ON m.id = r.monster_id
WHERE p.name = 'キングスライム';

-- メタルキングの作り方
SELECT r.kind AS 種類, r.raw AS 配合 FROM recipes r
JOIN monsters m ON m.id = r.monster_id WHERE m.name = 'メタルキング';

-- 「やいばのボディ」を持つモンスター
SELECT m.name, m.rank, t.size_label, t.level
FROM monster_traits t JOIN monsters m ON m.id = t.monster_id
WHERE t.name = 'やいばのボディ';

-- Sサイズで電撃を無効(100)以上にできるモンスター
SELECT m.name, m.rank, r.value
FROM resistances r
JOIN resistance_attributes a ON a.no = r.attr_no
JOIN monsters m ON m.id = r.monster_id
WHERE a.name = '電撃' AND r.size = 'S' AND r.value >= 100;

-- カレキ地方でスカウトできるモンスター
SELECT m.name, m.rank, a.detail
FROM acquisitions a JOIN monsters m ON m.id = a.monster_id
WHERE a.method = 'スカウト' AND a.detail LIKE 'カレキ地方%';
