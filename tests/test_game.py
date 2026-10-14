"""Tests de la logique et des sauvegardes.  Lancer : python -m unittest discover tests"""
import json
import os
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tycoon import save as savefile  # noqa: E402
from tycoon.content import STAR_UNIT as STAR_UNIT_FOR_TESTS  # noqa: E402
from tycoon.game import STAT_DEFAULTS, Game  # noqa: E402

# Sauvegarde au format v1 (celui de la toute première version du jeu).
V1_SAVE = {
    "money": 4.78e17, "run_earned": 4.85e17, "total_earned": 4.86e17, "stars": 3406,
    "stars_total": 15078, "rebirths": 2,
    "perks": {"offline": 5, "land": 6, "start": 8, "deal": 10, "prod": 13, "click": 10},
    "slots": [{"b": "star", "lvl": 50 + k, "spent": 4e14} for k in range(6)] + [None],
    "pos": [219, 1392], "last_seen": 1791470237.5, "version": 1,
}


def layout_game():
    g = Game()
    g.slots = [{"b": "farm", "lvl": 12, "spent": 1}, {"b": "farm", "lvl": 8, "spent": 1},
               {"b": "saw", "lvl": 5, "spent": 1}, None, {"b": "mine", "lvl": 30, "spent": 1}]
    g.stars_total = 5
    g.perks = {"prod": 2}
    return g


class TempSaveDir(unittest.TestCase):
    def setUp(self):
        self.tmp = tempfile.TemporaryDirectory()
        self.old_env = os.environ.get("TASKBAR_TYCOON_DIR")
        os.environ["TASKBAR_TYCOON_DIR"] = self.tmp.name

    def tearDown(self):
        if self.old_env is None:
            os.environ.pop("TASKBAR_TYCOON_DIR", None)
        else:
            os.environ["TASKBAR_TYCOON_DIR"] = self.old_env
        self.tmp.cleanup()


class EconomyTests(unittest.TestCase):
    def test_income_matches_v1_formula(self):
        # Valeurs relevées sur le code d'origine avant la réorganisation en modules.
        g = layout_game()
        self.assertAlmostEqual(g.income(), 8190.0, places=6)
        costs = [g.upgrade_cost(s) for s in g.slots if s]
        for got, want in zip(costs, [53.496602689535976, 25.798901759999993,
                                     179.15903999999995, 213638.6824197926]):
            self.assertAlmostEqual(got, want, places=6)

    def test_same_type_neighbours_give_synergy(self):
        g = layout_game()
        self.assertEqual(g.adjacency(0), [("synergie", 0.25)])
        self.assertEqual(g.adjacency(2), [])
        self.assertAlmostEqual(g.adjacency_mult(1), 1.25)

    def test_rebirth_keeps_stars_and_resets_run(self):
        g = Game()
        g.earn(1e7)
        g.build(0, "farm")
        gain = g.rebirth()
        self.assertEqual(gain, 10)
        self.assertEqual((g.stars, g.stars_total, g.rebirths), (10, 10, 1))
        self.assertEqual(g.run_earned, 0)
        self.assertTrue(all(s is None for s in g.slots))
        self.assertEqual(g.rebirth(), 0)

    def test_land_perk_adds_a_slot(self):
        g = Game()
        g.stars = 10
        self.assertTrue(g.buy_perk("land"))
        self.assertEqual(len(g.slots), 6)
        self.assertEqual(g.stars, 8)


class EventAndStatsTests(unittest.TestCase):
    def test_events_reach_listeners(self):
        g = Game()
        seen = []
        for ev in ("build", "upgrade", "click", "sell", "rebirth"):
            g.on(ev, lambda game, ev=ev, **d: seen.append((ev, d)))
        g.money = 1e9
        g.build(0, "farm")
        g.upgrade(0, 3)
        g.click()
        g.sell(0)
        self.assertEqual([e for e, _ in seen], ["build", "upgrade", "click", "sell"])
        self.assertEqual(seen[1][1], {"i": 0, "levels": 3})

    def test_stats_are_tracked(self):
        g = Game()
        g.money = 1e9
        g.build(0, "farm")
        g.upgrade(0, 4)
        g.click()
        g.advance(2.0)
        st = g.stats
        self.assertEqual(st["buildings_built"], 1)
        self.assertEqual(st["upgrades"], 4)
        self.assertEqual(st["max_level"], 5)
        self.assertEqual(st["clicks"], 1)
        self.assertAlmostEqual(st["play_time"], 2.0)
        self.assertGreater(st["best_income"], 0)

    def test_rebirth_records_fastest_run(self):
        g = Game()
        g.advance(30)
        g.earn(1e6)
        g.rebirth()
        self.assertAlmostEqual(g.stats["fastest_rebirth"], 30)
        self.assertEqual(g.stats["run_time"], 0)

    def test_wipe_keeps_listeners(self):
        g = Game()
        seen = []
        g.on("click", lambda game, **d: seen.append(d))
        g.money = 99
        g.wipe()
        self.assertEqual(g.money, 10)
        g.click()
        self.assertEqual(len(seen), 1)
        self.assertEqual(g.stats["clicks"], 1)


class TranscendTests(unittest.TestCase):
    def test_relic_gain_uses_fourth_root(self):
        g = Game()
        g.stars_total = 999_999
        self.assertEqual(g.relics_gain(), 0)
        g.stars_total = 1_000_000
        self.assertEqual(g.relics_gain(), 3)
        g.stars_total = 3_301_827          # la vraie partie au moment de cette version
        self.assertEqual(g.relics_gain(), 4)
        g.stars_total = 16_000_000         # 16x plus d'étoiles -> 2x plus de reliques
        self.assertEqual(g.relics_gain(), 6)

    def test_next_relic_threshold_is_exact(self):
        g = Game()
        for stars in (1e6, 2.5e6, 4e7, 9e9):
            g.stars_total = int(stars)
            need = g.next_relic_at()
            before = g.relics_gain()
            g.stars_total = int(need) + 1
            self.assertEqual(g.relics_gain(), before + 1)

    def test_pending_stars_count(self):
        g = Game()
        g.stars_total = 900_000
        g.run_earned = STAR_UNIT_FOR_TESTS * 200_000 ** 2   # +200K étoiles en attente
        self.assertEqual(g.transcend_stars(), 1_100_000)
        self.assertEqual(g.relics_gain(), 3)

    def test_transcend_resets_stars_and_keeps_relics(self):
        g = Game()
        g.stars, g.stars_total, g.rebirths = 50, 2_000_000, 7
        g.perks = {"prod": 5, "land": 3, "start": 2}
        g.money = 1e20
        g.build(0, "star")
        seen = []
        g.on("transcend", lambda game, **d: seen.append(d))
        gain = g.transcend()
        self.assertEqual(gain, 3)
        self.assertEqual(seen, [{"gain": 3, "stars": 2_000_000}])
        self.assertEqual((g.stars, g.stars_total, g.rebirths), (0, 0, 0))
        self.assertEqual((g.relics, g.relics_total, g.transcendences), (3, 3, 1))
        self.assertEqual(g.perks, {})
        self.assertEqual(g.money, 10)
        self.assertEqual(len(g.slots), 5)
        self.assertTrue(all(s is None for s in g.slots))
        self.assertEqual(g.transcend(), 0)

    def test_heritage_keeps_star_perks_except_productivity(self):
        g = Game()
        g.relic_perks = {"heritage": 1}
        g.stars_total = 1_000_000
        g.perks = {"prod": 5, "land": 3, "start": 2}
        g.transcend()
        self.assertEqual(g.perks, {"land": 3, "start": 2})
        self.assertEqual(len(g.slots), 8)
        self.assertEqual(g.money, 1000)

    def test_relics_multiply_income(self):
        g = layout_game()
        base = g.income()
        g.relics_total = 2              # +50 % chacune
        self.assertAlmostEqual(g.income(), base * 2)
        g.relic_perks = {"cosmos": 1}   # x2
        self.assertAlmostEqual(g.income(), base * 4)

    def test_echo_raises_star_bonus(self):
        g = Game()
        g.stars_total = 10
        self.assertAlmostEqual(g.mult(), 2.0)
        g.relic_perks = {"echo": 5}
        self.assertAlmostEqual(g.mult(), 3.0)

    def test_buy_relic(self):
        g = Game()
        g.relics = 3
        self.assertTrue(g.buy_relic("cosmos"))     # coûte 1
        self.assertFalse(g.buy_relic("cosmos"))    # coûte 3, il en reste 2
        self.assertTrue(g.buy_relic("heritage"))   # coûte 2
        self.assertFalse(g.buy_relic("heritage"))  # max 1
        self.assertEqual(g.relics, 0)

    def test_horizon_and_warp(self):
        g = Game()
        g.relic_perks = {"horizon": 2, "warp": 1}
        self.assertEqual(g.max_slots(), 18)
        g.slots = [None] * 16
        g.money = 1e30
        self.assertTrue(g.buy_slot())
        self.assertEqual(g.offline_cap(), 12 * 3600)

    def test_cosmic_buildings_need_transcendence(self):
        g = Game()
        g.money = 1e30
        self.assertFalse(g.build(0, "hole"))
        g.transcendences = 1
        self.assertTrue(g.build(0, "hole"))
        self.assertFalse(g.build(1, "nebula"))


class SaveTests(TempSaveDir):
    def test_v1_save_migrates_without_loss(self):
        with open(savefile.save_path(), "w", encoding="utf-8") as f:
            json.dump(V1_SAVE, f)
        data = savefile.load_save()
        self.assertEqual(data["version"], savefile.SAVE_VERSION)
        self.assertEqual(data["stats"]["max_level"], 55)
        self.assertEqual(data["stats"]["rebirths_total"], 2)
        self.assertTrue(os.path.exists(os.path.join(self.tmp.name, "save.v1.bak")))
        g = Game()
        g.from_dict(data)
        self.assertEqual((g.relics, g.relics_total, g.transcendences), (0, 0, 0))
        self.assertEqual((g.stars, g.stars_total, g.rebirths), (3406, 15078, 2))
        self.assertEqual(g.perks["prod"], 13)
        self.assertEqual(len(g.slots), 7)
        self.assertEqual(g.slots[5]["lvl"], 55)

    def test_roundtrip(self):
        g = layout_game()
        g.advance(5)
        savefile.write_save(dict(g.to_dict(), pos=[1, 2]))
        data = savefile.load_save()
        h = Game()
        h.from_dict(data)
        self.assertAlmostEqual(h.income(), g.income())
        self.assertEqual(h.stats, g.stats)
        self.assertEqual(data["pos"], [1, 2])

    def test_unknown_stats_and_buildings_are_ignored(self):
        g = Game()
        g.from_dict({"slots": [{"b": "nope", "lvl": 3}, {"b": "farm", "lvl": 2}],
                     "stats": {"clicks": 4, "bogus": 1}})
        self.assertIsNone(g.slots[0])
        self.assertEqual(g.slots[1]["lvl"], 2)
        self.assertEqual(g.stats["clicks"], 4)
        self.assertNotIn("bogus", g.stats)
        self.assertEqual(set(g.stats), set(STAT_DEFAULTS))

    def test_corrupt_save_is_set_aside(self):
        with open(savefile.save_path(), "w", encoding="utf-8") as f:
            f.write("{pas du json")
        self.assertIsNone(savefile.load_save())
        self.assertTrue(os.path.exists(savefile.save_path() + ".corrupt"))

    def test_missing_save(self):
        self.assertIsNone(savefile.load_save())


if __name__ == "__main__":
    unittest.main()
