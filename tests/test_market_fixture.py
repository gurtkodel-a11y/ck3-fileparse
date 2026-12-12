"""
Offline regression test for the market evaluator, using the Murchad of Munster
1066.12.17 fixture (no save needed).  Expected values were checked by the user
against the running game.

    python -m unittest tests.test_market_fixture
"""

import sys
import unittest
from pathlib import Path

ROOT = Path(__file__).resolve().parent.parent
sys.path.insert(0, str(ROOT))

from ck3 import trade_data as td
from ck3.evaluators.market import MarketEvaluator
from scripts.extract_market_fixture import load_fixture

FIXTURE = ROOT / "mechanics/ck3_1_21_reference/save_samples/murchad_1066_12_17_market_fixture.json.gz"


class MurchadMarket(unittest.TestCase):
    @classmethod
    def setUpClass(cls):
        gs = load_fixture(FIXTURE)
        cls.ev = MarketEvaluator(gs, gs.played_character_id)
        cls.report = cls.ev.report()
        cls.home = cls.report.markets[0]

    def test_good_index_mapping(self):
        self.assertEqual(len(td.goods()), 44)
        self.assertEqual(td.goods()[11], "trade_good_cattle")
        self.assertEqual(td.goods()[40], "trade_good_salt")

    def test_home_market(self):
        self.assertEqual(self.home.name, "Munsterian Market")
        self.assertTrue(self.home.is_home)
        self.assertEqual(self.home.owner_name, "Rógnvaldr")
        self.assertEqual(self.home.owner_relation, "in your realm")
        self.assertEqual(td.toll_label(self.home.toll_level), "Medium")
        self.assertAlmostEqual(self.home.toll_rate, 0.03)

    def test_balances(self):
        by_good = {g.good: g for g in self.home.goods}
        fish = by_good["trade_good_fish"]
        self.assertAlmostEqual(fish.produced, 257.25)
        cattle = by_good["trade_good_cattle"]
        self.assertAlmostEqual(cattle.surplus, 77)
        self.assertAlmostEqual(cattle.exported, 38.5)
        textiles = by_good["trade_good_textiles"]
        self.assertAlmostEqual(textiles.shortage, 24 - 11.68218, places=3)
        self.assertEqual(by_good["trade_good_salt"].shortage, 0)   # need met by import

    def test_commission(self):
        self.assertEqual(len(self.report.commissions), 1)
        route = self.report.commissions[0]
        self.assertEqual(route.expires, "1076.11.6")
        self.assertEqual(route.goods, ["trade_good_textiles"])
        self.assertIn("Luimneach Company", route.owner_label)

    def test_reach_split(self):
        """Goods the user was offered are all within 13 steps; those not offered, 17+."""
        dist = {s.good: s.distance for s in self.home.sources}
        for good in ("grain", "horses", "stone", "iron", "hemp", "millet", "wine"):
            self.assertLessEqual(dist["trade_good_" + good], 13)
        for good in ("beer", "medicaments", "amber", "incense"):
            self.assertGreaterEqual(dist["trade_good_" + good], 17)
        self.assertNotIn("trade_good_rice", dist)       # 36 steps: beyond the cap
        self.assertLessEqual(max(dist.values()), 25)

    def test_five_routes_stop_here(self):
        self.assertEqual(len(self.home.routes), 5)

    def test_shortage_subtracts_leftover_output(self):
        """Game-validated, Vratislav 1070.7.2: shortage = need - production - import."""
        from ck3.evaluators.market import GoodBalance
        cases = [  # need, local, imported, shown in game
            (15, 1.75, 0, 13.25),        # honey
            (15, 2.5, 0, 12.5),          # horses
            (165, 1.25, 62.2076, 101.54),  # furs, after commissions
            (63, 2, 0, 61),              # Moravia textiles
        ]
        for need, local, imp, shown in cases:
            g = GoodBalance("g", 0, 0, 0, need, imp, local=local)
            self.assertAlmostEqual(g.shortage, shown, places=1)

    def test_transaction_gold_matches_game(self):
        """Game shows Amber: -1.97 at Masurian, +2.69 at Bohemian (net +0.71/month)."""
        from ck3.evaluators.market import Transaction
        buy = Transaction("buy", 1, "Masurian Market", "trade_good_amber", 32.41355, 0.06105)
        sell = Transaction("sell", 2, "Bohemian Market", "trade_good_amber", 32.41355, 0.08311)
        self.assertAlmostEqual(buy.gold, -1.98, places=2)
        self.assertAlmostEqual(sell.gold, 2.69, places=2)
        self.assertAlmostEqual(buy.gold + sell.gold, 0.715, places=2)

    def test_surplus_after_exports(self):
        """The game's 'Surplus' is after exports (Vratislav wood: 137 - 85 = 52)."""
        from ck3.evaluators.market import GoodBalance
        g = GoodBalance("trade_good_wood", 417, 137, 85, 0, 0)
        self.assertEqual(g.spare, 52)

    def test_modifier_labels(self):
        from ck3.evaluators.market import modifier_label
        self.assertEqual(modifier_label("gdp_market_recently_sieged_capacity_modifier"),
                         "Recently sieged (capacity)")
        self.assertEqual(modifier_label("gdp_epidemic_2_trade_modifier"), "Epidemic 2 (trade)")
        self.assertEqual(modifier_label("trade_cooperation_modifier"), "Trade cooperation")

    def test_market_names_unique(self):
        names = [self.ev.market_name(m) for m in self.ev._markets]
        self.assertEqual(len(names), len(set(names)))

    def test_foreign_market(self):
        flanders = self.ev.market(self.ev.find("flemish")[0])
        self.assertEqual(flanders.owner_relation, "foreign")
        self.assertEqual(flanders.baronies_in_realm, 0)


if __name__ == "__main__":
    unittest.main()
