import unittest

from dqm4scraper.statrules import calc_cap, family_bonus_percent

TARGETS = {
    "スライム": {"hp", "agi", "wis"}, "ドラゴン": {"hp", "mp", "atk"}, "自然": {"def", "agi", "wis"},
    "魔獣": {"mp", "def", "agi"}, "悪魔": {"mp", "atk", "def"}, "ゾンビ": {"hp", "mp", "agi"},
    "物質": {"atk", "def", "wis"}, "???": {"hp", "atk", "wis"},
}


class StatRulesTest(unittest.TestCase):
    def test_gamewith_example(self):
        # 575829 の例: メタルハンター(S, +5) 攻撃 680, 系統B 0.6%, 1〜2回行動 0.9, いのちしらず +100 → 715
        self.assertEqual(calc_cap(680, 0.12, 5, 1.0, 0.9, 100), 715)
        self.assertEqual(calc_cap(680, 0, 5, 1.0, 0.9, 100), 712)

    def test_family_bonus_max_agi(self):
        # 575829 の例: 祖父母 スライム・自然・魔獣・ゾンビ、両親 スライム・自然 → 素早 0.20%
        b = family_bonus_percent("agi", ["スライム", "自然"], ["スライム", "自然", "魔獣", "ゾンビ"],
                                 TARGETS, 0.02, 0.04, 0.04)
        self.assertAlmostEqual(b, 0.20)

    def test_mixed_bonus_requires_four_distinct(self):
        b = family_bonus_percent("mp", [], ["スライム", "スライム", "自然", "物質"], TARGETS, 0.02, 0.04, 0.04)
        self.assertAlmostEqual(b, 0.0)


if __name__ == "__main__":
    unittest.main()
