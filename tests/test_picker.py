"""Tests du contenu du menu Construire (picker.build_options), sans fenêtre."""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tycoon.content import TRANSCEND_MIN  # noqa: E402
from tycoon.game import Game  # noqa: E402
from tycoon.picker import build_options, signed  # noqa: E402

Game.PROGRESSIVE = False


class BuildOptionsTests(unittest.TestCase):
    def test_new_game_offers_cheap_buildings_and_a_single_mystery(self):
        g = Game()
        opts = build_options(g, 0)
        kinds = [o["kind"] for o in opts]
        self.assertEqual(opts[0]["b"]["id"], "farm")
        self.assertEqual(opts[0]["kind"], "build")
        self.assertEqual(kinds.count("mystery"), 1)     # les bâtiments trop loin restent une surprise
        self.assertEqual(kinds[-1], "mystery")
        self.assertNotIn("teaser", kinds)

    def test_preview_is_the_game_preview(self):
        g = Game()
        g.money = 1e6
        g.build(0, "farm")
        for o in build_options(g, 1):
            if o["kind"] == "build":
                self.assertEqual(o["pv"], g.placement_preview(1, o["b"]["id"]))
                self.assertEqual(o["cost"], g.build_cost(o["b"]["id"]))
        self.assertEqual(g.slots[1], None)              # l'aperçu ne pose rien

    def test_rich_player_sees_everything_unlocked(self):
        g = Game()
        g.money = g.run_earned = 1e30
        kinds = [o["kind"] for o in build_options(g, 0)]
        self.assertNotIn("mystery", kinds)

    def test_cosmic_teaser_only_when_transcendence_is_near(self):
        g = Game()
        self.assertNotIn("teaser", [o["kind"] for o in build_options(g, 0)])
        g.stars_total = g.stars = TRANSCEND_MIN
        self.assertEqual([o["kind"] for o in build_options(g, 0)].count("teaser"), 1)

    def test_monoculture_offers_only_the_type_already_built(self):
        g = Game()
        g.start_challenge("monoculture")
        g.money = 1e9
        g.build(0, "farm")
        ids = {o["b"]["id"] for o in build_options(g, 1) if o["kind"] == "build"}
        self.assertEqual(ids, {"farm"})

    def test_signed(self):
        self.assertEqual(signed(1500, "/s"), "+1.50K/s")
        self.assertEqual(signed(-2.5e6, "/s"), "−2.50M/s")
        self.assertEqual(signed(0), "+0")


if __name__ == "__main__":
    unittest.main()
