"""Tests de la logique et des sauvegardes.  Lancer : python -m unittest discover tests"""
import json
import os
import random
import sys
import tempfile
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tycoon import save as savefile  # noqa: E402
from tycoon.achievements import ACHIEVEMENTS, CATEGORIES  # noqa: E402
from tycoon.cards import CMAP, level_for  # noqa: E402
from tycoon.content import STAR_UNIT as STAR_UNIT_FOR_TESTS  # noqa: E402
from tycoon.game import STAT_DEFAULTS, Game  # noqa: E402

# Ces tests visent les fonctionnalités elles-mêmes : tout est débloqué d'office.
# La progression (déblocages) a ses propres tests, qui la réactivent par partie.
Game.PROGRESSIVE = False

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
    def test_income_formula(self):
        # Ferme 12 : 0.5 x 12 x 2 (palier 10) x 1.25 (Ferme)              = 15
        # Ferme 8  : 0.5 x 8 x (1 + 0.25 Ferme + 0.40 Village)            = 6.6
        # Scierie 5 : 4 x 5 x 1.40 (Village)                               = 28
        # Mine 30  : 30 x 30 x 4 (paliers 10 et 25), sans voisin          = 3600
        # Multiplicateur : (1 + 0.1 x 5 étoiles) x (1 + 0.25 x 2 Productivité) = 2.25
        g = layout_game()
        self.assertAlmostEqual(g.income(), 3649.6 * 2.25, places=6)
        # Les coûts sont ceux de la toute première version.
        costs = [g.upgrade_cost(s) for s in g.slots if s]
        for got, want in zip(costs, [53.496602689535976, 25.798901759999993,
                                     179.15903999999995, 213638.6824197926]):
            self.assertAlmostEqual(got, want, places=6)

    def test_same_type_neighbours_give_synergy(self):
        g = layout_game()
        self.assertEqual(g.adjacency(0), [("Synergie", 0.25)])
        self.assertEqual(g.adjacency(4), [])
        self.assertAlmostEqual(g.adjacency_mult(1), 1.65)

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


def row(*bids):
    g = Game()
    g.slots = [{"b": b, "lvl": 1, "spent": 0} if b else None for b in bids]
    return g


class NeighbourTests(unittest.TestCase):
    def test_village_works_both_ways(self):
        g = row("farm", "saw")
        self.assertEqual(g.adjacency(0), [("Village", 0.40)])
        self.assertEqual(g.adjacency(1), [("Village", 0.40)])
        self.assertEqual(g.link(0, 1), (0.40, 0.40))

    def test_pollution_is_one_way(self):
        g = row("farm", "factory")
        self.assertEqual(g.adjacency(0), [("Pollution", -0.30)])
        self.assertEqual(g.adjacency(1), [])
        self.assertEqual(g.link(0, 1), (-0.30, 0))

    def test_effects_stack(self):
        g = row("saw", "farm", "factory")
        self.assertAlmostEqual(g.adjacency_mult(1), 1.10)

    def test_same_type_exceptions(self):
        self.assertEqual(row("bank", "bank").adjacency(0), [("Concurrence", -0.20)])
        self.assertEqual(row("star", "star").adjacency(0), [("Surchauffe", -0.15)])
        self.assertEqual(row("nebula", "nebula").adjacency(0), [("Amas", 0.50)])

    def test_wildcards(self):
        g = row("farm", "hole", "star")
        self.assertEqual(g.adjacency(0), [("Gravité", -0.40)])
        self.assertEqual(g.adjacency(1), [("Accrétion", 0.80)])
        self.assertEqual(g.adjacency(2), [("Gravité", -0.40)])
        g = row("multi", "farm")
        self.assertEqual(g.adjacency(0), [("Convergence", 0.30)])
        self.assertEqual(g.adjacency(1), [])

    def test_multiplier_never_negative(self):
        g = row("multi", "multi", "multi")
        self.assertEqual(g.adjacency_mult(1), 0.0)
        self.assertEqual(g.slot_income(1), 0.0)

    def test_lab_aura_boosts_whole_bar(self):
        alone = row("farm", None, None).income()
        g = row("farm", None, "lab")
        self.assertAlmostEqual(g.aura_mult(), 1.05)
        self.assertAlmostEqual(g.slot_income(0), alone * 1.05)
        g = row("farm", None, "lab", None, "lab")
        self.assertAlmostEqual(g.slot_income(0), alone * 1.10)

    def test_portal_copies_neighbours(self):
        g = row("farm", "portal", "saw")
        expected = 0.20 * (g._base_income(0) + g._base_income(2))
        self.assertAlmostEqual(g.copied_income(1), expected)
        self.assertAlmostEqual(g.slot_income(1), g._base_income(1) + expected)
        g = row("portal", "portal")          # deux portails ne se copient pas
        self.assertEqual(g.copied_income(0), 0)

    def test_preview_does_not_change_the_game(self):
        g = row("saw", None, "factory")
        g.money = 123
        before = g.income()
        pv = g.placement_preview(1, "farm")
        self.assertIsNone(g.slots[1])
        self.assertEqual(g.income(), before)
        self.assertAlmostEqual(pv["own_pct"], 0.40 - 0.30)
        self.assertGreater(pv["neighbors_delta"], 0)      # la Scierie gagne le Village
        self.assertAlmostEqual(pv["delta"], g.income_if(1, {"b": "farm", "lvl": 1, "spent": 0}) - before)


class AchievementTests(unittest.TestCase):
    def test_catalogue_is_consistent(self):
        self.assertGreaterEqual(len(ACHIEVEMENTS), 40)
        self.assertEqual(len({a["id"] for a in ACHIEVEMENTS}), len(ACHIEVEMENTS))
        for a in ACHIEVEMENTS:
            self.assertIn(a["cat"], CATEGORIES)
            self.assertIn(a["cond"](Game()), (True, False))   # aucune condition ne plante

    def test_unlock_on_action_with_bonus(self):
        g = Game()
        seen = []
        g.on("achievement", lambda game, aid: seen.append(aid))
        base = g.mult()
        g.build(0, "farm")
        self.assertIn("build_1", g.achievements)
        self.assertEqual(seen.count("build_1"), 1)
        self.assertAlmostEqual(g.mult(), base * (1 + 0.02 * len(g.achievements)))
        g.build(1, "farm")
        self.assertEqual(seen.count("build_1"), 1)            # jamais deux fois

    def test_money_checked_every_second(self):
        g = Game()
        g.earn(5000)
        self.assertNotIn("earn_1e+03", g.achievements)
        g.advance(0.5)
        self.assertNotIn("earn_1e+03", g.achievements)
        g.advance(0.6)
        self.assertIn("earn_1e+03", g.achievements)

    def test_secret_regrets(self):
        g = Game()
        g.slots[0] = {"b": "farm", "lvl": 50, "spent": 1}
        g.sell(0)
        self.assertIn("regrets", g.achievements)

    def test_neighbour_achievements(self):
        g = Game()
        g.money = 1e9
        g.build(0, "farm")
        g.build(1, "saw")
        self.assertIn("pair_village", g.achievements)

    def test_achievements_survive_rebirth_and_transcend_but_not_wipe(self):
        g = Game()
        g.build(0, "farm")
        g.earn(1e7)
        g.rebirth()
        g.stars_total = 1_000_000
        g.transcend()
        self.assertIn("build_1", g.achievements)
        self.assertIn("transcend_1", g.achievements)
        g.wipe()
        self.assertEqual(g.achievements, {})

    def test_old_save_unlocks_retroactively(self):
        g = Game()
        g.from_dict(savefile.migrate(json.loads(json.dumps(V1_SAVE))))
        self.assertEqual(g.achievements, {})
        new = set(g.check_achievements())
        self.assertTrue({"earn_1e+15", "level_50", "sauna", "stars_1k", "perk_max_1",
                         "rebirth_1"} <= new)
        self.assertNotIn("perk_max_all", new)      # la Chance, ajoutée plus tard, n'est pas au max
        self.assertNotIn("earn_1e+18", new)
        self.assertNotIn("transcend_1", new)

    def test_deepcopy_does_not_touch_the_original(self):
        import copy
        g = Game()
        g.money = 1e9
        h = copy.deepcopy(g)
        h.build(0, "farm")
        self.assertEqual(g.stats["buildings_built"], 0)
        self.assertEqual(g.achievements, {})
        self.assertIsNone(g.slots[0])
        self.assertEqual(h.stats["buildings_built"], 1)


def coin_game(seed=1):
    g = row("farm", None, "saw")
    g.rng = random.Random(seed)
    g.coin_timer = 5
    return g


class CoinTests(unittest.TestCase):
    def test_coin_spawns_on_a_building_then_expires(self):
        g = coin_game()
        events = []
        for ev in ("coin_spawn", "coin_missed"):
            g.on(ev, lambda game, ev=ev, **d: events.append((ev, d["i"])))
        g.tick_coin(4)
        self.assertIsNone(g.coin)
        g.tick_coin(1)
        self.assertIn(g.coin["slot"], (0, 2))      # jamais sur la case vide
        g.tick_coin(11.9)
        self.assertIsNotNone(g.coin)
        g.tick_coin(0.2)
        self.assertIsNone(g.coin)
        self.assertEqual([e for e, _ in events], ["coin_spawn", "coin_missed"])
        self.assertEqual(g.stats["coins_missed"], 1)

    def test_no_coin_on_empty_bar(self):
        g = Game()
        g.coin_timer = 0.1
        g.tick_coin(1)
        self.assertIsNone(g.coin)
        self.assertEqual(g.coin_timer, 30.0)

    def test_luck_shortens_the_wait(self):
        g = Game()
        g.rng = random.Random(3)
        plain = g.next_coin_delay()
        g.rng = random.Random(3)
        g.perks["luck"] = 10
        self.assertAlmostEqual(g.next_coin_delay(), plain / 2)

    def test_collect_only_on_its_tile(self):
        g = coin_game()
        g.coin = {"slot": 2, "left": 5}
        self.assertIsNone(g.collect_coin(0))
        self.assertIsNotNone(g.collect_coin(2))
        self.assertIsNone(g.coin)
        self.assertEqual(g.stats["coins_clicked"], 1)
        self.assertIn("coins_1", g.achievements)

    def test_frenzy_multiplies_then_fades(self):
        g = coin_game()
        base = g.income() / g.achievement_mult()      # ramasser débloque des succès : on les retire
        g.coin = {"slot": 0, "left": 5}
        g.collect_coin(0, "frenzy")
        self.assertAlmostEqual(g.income() / g.achievement_mult(), base * 7, places=6)
        g.advance(29)
        self.assertEqual(g.buff_mult(), 7)
        g.advance(1.5)
        self.assertEqual(g.buff_mult(), 1)

    def test_frenzy_does_not_last_offline(self):
        g = coin_game()
        g.coin = {"slot": 0, "left": 5}
        g.collect_coin(0, "frenzy")
        g.offline(3600)
        self.assertEqual(g.buffs, {})

    def test_jackpot_gives_15_minutes(self):
        g = coin_game()
        inc = g.income()
        g.coin = {"slot": 0, "left": 5}
        before = g.money
        res = g.collect_coin(0, "jackpot")
        self.assertAlmostEqual(res["value"], inc * 900)
        self.assertAlmostEqual(g.money - before, inc * 900)

    def test_helper_gives_free_levels(self):
        g = coin_game()
        g.coin = {"slot": 2, "left": 5}
        money = g.money
        g.collect_coin(2, "helper")
        self.assertEqual(g.slots[2]["lvl"], 6)
        self.assertEqual(g.money, money)
        self.assertEqual(g.stats["max_level"], 6)

    def test_helper_on_emptied_tile_becomes_jackpot(self):
        g = coin_game()
        g.coin = {"slot": 2, "left": 5}
        g.slots[2] = None
        self.assertEqual(g.collect_coin(2, "helper")["effect"], "jackpot")

    def test_shooting_star(self):
        g = coin_game()
        g.run_earned = STAR_UNIT_FOR_TESTS * 1000 ** 2   # 1000 étoiles en attente
        g.coin = {"slot": 0, "left": 5}
        g.collect_coin(0, "shooting_star")
        self.assertEqual((g.stars, g.stars_total), (100, 100))

    def test_random_effects_follow_weights(self):
        g = coin_game(seed=42)
        counts = {}
        for _ in range(2000):
            g.coin = {"slot": 0, "left": 5}
            e = g.collect_coin(0)["effect"]
            counts[e] = counts.get(e, 0) + 1
        self.assertEqual(set(counts), {"frenzy", "jackpot", "helper", "chest", "shooting_star"})
        self.assertGreater(counts["frenzy"], counts["helper"])
        self.assertLess(counts["shooting_star"], 200)


def with_card(g, cid, copies=1):
    g.cards[cid] = copies
    if cid not in g.equipped:
        g.equipped.append(cid)
    return g


class ChestTests(unittest.TestCase):
    def test_levels_follow_copies(self):
        compost = CMAP["compost"]
        self.assertEqual([level_for(n, compost) for n in (0, 1, 2, 3, 4, 8, 16, 99)], [0, 1, 2, 2, 3, 4, 5, 5])
        self.assertEqual(level_for(5, CMAP["bridge"]), 1)          # le Pont n'a qu'un niveau

    def test_open_chest_and_auto_equip(self):
        g = Game()
        g.rng = random.Random(7)
        g.chests = 1
        res = g.open_chest()
        self.assertTrue(res["new"])
        self.assertEqual(g.cards[res["cid"]], 1)
        self.assertEqual(g.equipped, [res["cid"]])
        self.assertIn("card_1", g.achievements)
        self.assertEqual(g.chests, 1)               # le succès « Premier plan » offre un coffre
        g.chests = 0
        self.assertIsNone(g.open_chest())

    def test_pity_guarantees_an_epic(self):
        g = Game()
        g.rng = random.Random(1)
        g.pity = 19
        g.chests = 1
        self.assertIn(g.open_chest()["rarity"], ("epic", "legendary"))
        self.assertEqual(g.pity, 0)

    def test_rarity_weights(self):
        g = Game()
        g.rng = random.Random(5)
        g.chests = 4000
        counts = {}
        for _ in range(4000):
            r = g.open_chest()["rarity"]
            counts[r] = counts.get(r, 0) + 1
        self.assertGreater(counts["common"], counts["rare"])
        self.assertGreater(counts["rare"], counts["epic"])
        self.assertGreater(counts["epic"], counts["legendary"])
        self.assertGreater(counts["legendary"], 0)
        self.assertGreater(g.fragments, 0)          # les cartes au max donnent des fragments

    def test_duplicates_level_up_then_give_fragments(self):
        g = Game()
        g.cards["compost"] = 15
        res = g._add_card("compost")
        self.assertTrue(res["leveled"])
        self.assertEqual(res["level"], 5)
        res = g._add_card("compost")
        self.assertEqual(res["fragments"], 5)
        self.assertEqual(g.cards["compost"], 16)

    def test_craft(self):
        g = Game()
        g.fragments = 59
        self.assertIsNone(g.craft("filter"))         # 60 fragments pour une rare
        g.fragments = 60
        self.assertTrue(g.craft("filter")["new"])
        self.assertEqual(g.fragments, 0)

    def test_equip_limit(self):
        g = Game()
        for cid in ("compost", "dynamite", "magnet", "filter"):
            g.cards[cid] = 1
        self.assertTrue(all(g.equip(c) for c in ("compost", "dynamite", "magnet")))
        self.assertFalse(g.equip("filter"))          # 3 emplacements
        g.transcendences = 1
        self.assertTrue(g.equip("filter"))
        self.assertTrue(g.unequip("compost"))
        self.assertFalse(g.equip("bridge"))          # pas possédée

    def test_chest_sources(self):
        g = Game()
        g.on("chests", lambda game, count, source: None)
        self.assertEqual([Game.chests_for_rebirth(n) for n in (1, 9, 10, 999, 1000)], [1, 1, 2, 3, 4])
        g.earn(1e7)                                  # 10 étoiles -> 2 coffres
        before = g.chests
        g.rebirth()
        achievements_chests = len(g.achievements)
        self.assertGreaterEqual(g.chests - before, 2)
        g.chests = 0
        g.stars_total = 1_000_000
        g.transcend()
        self.assertGreaterEqual(g.chests, 5)
        self.assertGreater(achievements_chests, 0)

    def test_chest_price_grows_and_resets(self):
        g = row("farm")
        g.money = 1e9
        p1 = g.chest_price()
        self.assertTrue(g.buy_chest())
        self.assertAlmostEqual(g.chest_price(), p1 * 1.6)
        g.earn(1e7)
        g.rebirth()
        self.assertEqual(g.chests_bought_run, 0)

    def test_coin_can_drop_a_chest(self):
        g = coin_game()
        g.coin = {"slot": 0, "left": 5}
        g.collect_coin(0, "chest")
        self.assertGreaterEqual(g.chests, 1)


class CardEffectTests(unittest.TestCase):
    def test_filter_removes_pollution(self):
        g = row("farm", "factory")
        self.assertEqual(g.adjacency(0), [("Pollution", -0.30)])
        with_card(g, "filter")
        self.assertEqual(g.adjacency(0), [])
        g.cards["filter"] = 4                        # niveau 3
        self.assertEqual(g.adjacency(0), [("Filtre à particules", 0.2)])

    def test_cartel_and_architect_on_same_type(self):
        g = with_card(row("bank", "bank"), "cartel", 2)
        self.assertEqual(g.adjacency(0), [("Entente", 0.1)])
        g = with_card(row("farm", "farm"), "architect")
        self.assertAlmostEqual(g.adjacency_mult(0), 1.40)

    def test_new_rule_both_ways(self):
        g = with_card(row("farm", "bank"), "golden_fields")
        self.assertEqual(g.adjacency(0), [("Crédit agricole", 0.3)])
        self.assertEqual(g.adjacency(1), [("Crédit agricole", 0.3)])

    def test_bridge_jumps_one_empty_tile(self):
        g = row("farm", None, "saw", None, None, "farm")
        self.assertEqual(g._neighbors(0), [])
        with_card(g, "bridge")
        self.assertEqual(g._neighbors(0), [2])
        self.assertEqual(g._neighbors(2), [0])
        self.assertEqual(g._neighbors(5), [])        # deux cases vides : trop loin
        self.assertEqual(g.adjacency(0), [("Village", 0.40)])

    def test_cornerstone(self):
        g = row(None, "mine", "farm", "saw", "farm")
        base = g.adjacency_mult(1)
        with_card(g, "cornerstone")
        others = sum(max(0, sum(p for _, p in g.adjacency(j))) for j in (2, 3, 4))
        self.assertAlmostEqual(g.adjacency_mult(1), base + 0.25 * others)
        self.assertAlmostEqual(g.cornerstone_bonus(2), 0)

    def test_boost_copy_and_stars(self):
        g = row("farm")
        base = g.income()
        with_card(g, "compost")
        self.assertAlmostEqual(g.income(), base * 1.2)
        g = row("farm", "portal")
        before = g.copied_income(1)
        with_card(g, "echo_amp")
        self.assertAlmostEqual(g.copied_income(1), before * 1.5)
        g = Game()
        g.run_earned = STAR_UNIT_FOR_TESTS * 100 ** 2
        self.assertEqual(g.stars_gain(), 100)
        with_card(g, "astrologer")
        self.assertEqual(g.stars_gain(), 110)
        need = g.next_star_at()
        g.run_earned = need + 1
        self.assertEqual(g.stars_gain(), 111)

    def test_magnet_offline_click_jackpot(self):
        g = with_card(row("farm"), "magnet")
        self.assertEqual(g.coin_lifetime(), 15)
        g.coin_timer = 0
        g.tick_coin(0.1)
        self.assertEqual(g.coin["life"], 15)
        g = with_card(row("farm"), "night_shift")
        g.perks["offline"] = 5                       # déjà 100 % : la carte ne dépasse pas le plafond
        inc = g.income()
        gain, t = g.offline(100)
        self.assertAlmostEqual(gain, inc * 100)
        g = with_card(row("farm"), "fairy_fingers")
        self.assertAlmostEqual(g.click_value(), 1 + g.income() * 1.25)
        g = with_card(row("farm"), "prospector")
        g.coin = {"slot": 0, "left": 5}
        inc = g.income()
        self.assertAlmostEqual(g.collect_coin(0, "jackpot")["value"], inc * 900 * 1.2)

    def test_cards_survive_rebirth_and_transcend(self):
        g = with_card(Game(), "compost")
        g.earn(1e7)
        g.rebirth()
        g.stars_total = 1_000_000
        g.transcend()
        self.assertEqual(g.equipped, ["compost"])
        self.assertEqual(g.card_slots(), 4)


def evolved(bid, t, lvl=1):
    return {"b": bid, "lvl": lvl, "spent": 0, "t": t} if t else {"b": bid, "lvl": lvl, "spent": 0}


def row_t(*items):
    """row() avec des paliers : ("farm", 1) = Ranch, "saw" = Scierie de base, None = vide."""
    g = Game()
    g.slots = [None if it is None else (evolved(*it) if isinstance(it, tuple) else evolved(it, 0))
               for it in items]
    return g


class EvolutionTests(unittest.TestCase):
    def test_needs_level_50_and_money(self):
        g = Game()
        g.slots[0] = {"b": "farm", "lvl": 49, "spent": 0}
        g.money = 1e30
        self.assertFalse(g.can_evolve(0))
        g.slots[0]["lvl"] = 50
        self.assertTrue(g.can_evolve(0))
        cost = g.evolve_cost(0)
        self.assertAlmostEqual(cost, g.upgrade_cost(g.slots[0]) * 20)
        g.money = cost - 1
        self.assertFalse(g.evolve(0))
        g.money = cost
        self.assertTrue(g.evolve(0))
        self.assertEqual((g.slots[0]["t"], g.slots[0]["lvl"]), (1, 1))
        self.assertEqual(g.form(g.slots[0])["name"], "Ranch")
        self.assertEqual(g.forms_seen, ["ranch"])
        self.assertIn("evo_1", g.achievements)
        self.assertAlmostEqual(g.slots[0]["spent"], cost)

    def test_tier_multiplies_income_and_upgrade_cost(self):
        base, ranch, agro = row_t("farm"), row_t(("farm", 1)), row_t(("farm", 2))
        self.assertAlmostEqual(ranch.income(), base.income() * 10)
        self.assertAlmostEqual(agro.income(), base.income() * 100)
        self.assertAlmostEqual(ranch.upgrade_cost(ranch.slots[0]), base.upgrade_cost(base.slots[0]) * 2)
        self.assertAlmostEqual(agro.upgrade_cost(agro.slots[0]), base.upgrade_cost(base.slots[0]) * 4)

    def test_no_third_evolution_or_cosmic_evolution(self):
        g = row_t(("farm", 2, 80), ("hole", 0, 80))
        self.assertFalse(g.can_evolve(0))
        self.assertFalse(g.can_evolve(1))

    def test_form_rules_replace_family_rules(self):
        g = row_t(("farm", 1), "factory")             # le Ranch ne craint plus l'Usine
        self.assertEqual(g.adjacency(0), [("Fourrage", 0.10)])
        g = row_t("bank", ("farm", 1))                # ... mais gêne la Banque
        self.assertEqual(g.adjacency(0), [("Odeurs", -0.20)])
        g = row_t("farm", ("factory", 2))             # Usine robotisée : plus de pollution
        self.assertEqual(g.adjacency(0), [])
        g = row_t("farm", ("factory", 1))             # Chaîne de montage : pollue encore
        self.assertEqual(g.adjacency(0), [("Pollution", -0.30)])

    def test_forms_inherit_family_rules(self):
        g = row_t(("farm", 1), "saw")
        self.assertEqual(g.adjacency(0), [("Village", 0.40)])
        self.assertEqual(g.adjacency(1), [("Village", 0.40)])

    def test_same_family_uses_the_receivers_form(self):
        g = row_t(("star", 1), "star")
        self.assertEqual(g.adjacency(0), [("Essaim", 0.10)])
        self.assertEqual(g.adjacency(1), [("Surchauffe", -0.15)])
        self.assertEqual(row_t(("bank", 1), ("bank", 1)).adjacency(0), [("Place financière", 0.30)])

    def test_wildcards_auras_and_copies_of_forms(self):
        g = row_t("farm", ("mine", 2))
        self.assertEqual(g.adjacency(0), [("Séismes", -0.15)])
        g = row_t("farm", ("bank", 2))
        self.assertEqual(g.adjacency(0), [("Mécénat royal", 0.10)])
        self.assertAlmostEqual(row_t(("lab", 2)).aura_mult(), 1.10)
        g = row_t("farm", ("portal", 1))
        self.assertAlmostEqual(g.copied_income(1), 0.30 * g._base_income(0))

    def test_family_cards_still_apply_to_forms(self):
        g = with_card(row_t("farm", ("factory", 1)), "filter")
        self.assertEqual(g.adjacency(0), [])
        g = with_card(row_t(("farm", 1)), "compost")
        self.assertAlmostEqual(g.income(), row_t(("farm", 1)).income() * 1.2)

    def test_tier_saved_and_clamped(self):
        g = Game()
        g.from_dict({"slots": [{"b": "farm", "lvl": 3, "t": 9}, {"b": "hole", "lvl": 3, "t": 1}],
                     "forms_seen": ["ranch", "nope"]})
        self.assertEqual(g.slots[0]["t"], 2)
        self.assertNotIn("t", g.slots[1])
        self.assertEqual(g.forms_seen, ["ranch"])
        h = g.clone()
        self.assertEqual(h.slots[0]["t"], 2)

    def test_v5_migration(self):
        d = savefile.migrate(dict(V1_SAVE, version=5))
        self.assertEqual(d["forms_seen"], [])


def in_biome(g, bid):
    g.biome = bid
    return g


class BiomeTests(unittest.TestCase):
    def test_offers_are_rolled_once_per_run(self):
        g = Game()
        g.rng = random.Random(2)
        offers = g.ensure_biome_offers()
        self.assertEqual(len(offers), 3)
        self.assertNotIn("plains", offers)
        self.assertNotIn("rift", offers)               # pas avant une transcendance
        self.assertEqual(g.ensure_biome_offers(), offers)
        g.relic_perks["atlas"] = 2
        self.assertEqual(len(g.roll_biome_offers()), 5)

    def test_rebirth_into_an_offered_biome(self):
        g = Game()
        g.rng = random.Random(4)
        offers = g.ensure_biome_offers()
        g.earn(1e7)
        g.rebirth(offers[0])
        self.assertEqual(g.biome, offers[0])
        self.assertEqual(g.biomes_seen, [offers[0]])
        self.assertEqual(g.biome_offers, [])           # nouveau tirage pour la partie suivante
        self.assertIn("biome_1", g.achievements)

    def test_biome_not_offered_falls_back_to_plains(self):
        g = Game()
        g.biome_offers = ["desert", "forest", "tundra"]
        g.earn(1e7)
        g.rebirth("archipelago")
        self.assertEqual(g.biome, "plains")

    def test_desert_boosts_and_penalties(self):
        farm, mine = row("farm").income(), row("mine").income()
        self.assertAlmostEqual(in_biome(row("farm"), "desert").income(), farm * 0.5)
        self.assertAlmostEqual(in_biome(row("mine"), "desert").income(), mine * 2)

    def test_archipelago_doubles_neighbours_and_caps_slots(self):
        g = in_biome(row("farm", "saw"), "archipelago")
        self.assertEqual(g.adjacency(0), [("Village", 0.80)])
        self.assertEqual(g.max_slots(), 10)
        g = Game()
        g.perks["land"] = 6
        g.biome_offers = ["archipelago"]
        g.earn(1e7)
        g.rebirth("archipelago")
        self.assertEqual(len(g.slots), 10)              # 11 cases prévues, plafonnées à 10
        g.money = 1e30
        self.assertFalse(g.buy_slot())

    def test_metropolis_costs_and_offline(self):
        g = row("farm")
        cost_b, cost_u = g.build_cost("farm"), g.upgrade_cost(g.slots[0])
        in_biome(g, "metropolis")
        self.assertAlmostEqual(g.build_cost("farm"), cost_b * 0.7)
        self.assertAlmostEqual(g.upgrade_cost(g.slots[0]), cost_u * 0.7)
        self.assertEqual(g.offline(3600)[0], 0)

    def test_forest_moves_milestones(self):
        g = in_biome(row(("saw")), "forest")
        self.assertEqual(g.next_milestone(1), 5)
        self.assertEqual(g.milestone_mult(20), 4)       # paliers 5 et 20
        self.assertEqual(Game().milestone_mult(20), 2)

    def test_volcano_rule_and_tundra_stars(self):
        g = in_biome(row("farm", "factory"), "volcano")
        self.assertEqual(g.adjacency(0), [("Cendres", -0.60)])
        g = with_card(g, "filter")                     # une carte passe avant le biome
        self.assertEqual(g.adjacency(0), [])
        g = Game()
        g.run_earned = STAR_UNIT_FOR_TESTS * 100 ** 2
        in_biome(g, "tundra")
        self.assertEqual(g.stars_gain(), 150)
        g.run_earned = g.next_star_at() + 1
        self.assertEqual(g.stars_gain(), 151)

    def test_gold_coast_coins(self):
        g = Game()
        g.rng = random.Random(9)
        plain = g.next_coin_delay()
        g.rng = random.Random(9)
        in_biome(g, "gold_coast")
        self.assertAlmostEqual(g.next_coin_delay(), plain / 2)

    def test_rift_after_transcendence(self):
        g = Game()
        g.transcendences = 1
        self.assertIn("rift", g.available_biomes())
        hole, farm = row("hole"), row("farm")
        self.assertAlmostEqual(in_biome(row("hole"), "rift").income(), hole.income() * 3)
        self.assertAlmostEqual(in_biome(row("farm"), "rift").income(), farm.income() * 0.8)

    def test_transcend_returns_to_plains(self):
        g = in_biome(Game(), "desert")
        g.stars_total = 1_000_000
        g.transcend()
        self.assertEqual(g.biome, "plains")

    def test_biome_saved_and_migrated(self):
        g = in_biome(Game(), "forest")
        g.biome_offers, g.biomes_seen = ["desert", "tundra", "volcano"], ["forest"]
        h = g.clone()
        self.assertEqual((h.biome, h.biome_offers, h.biomes_seen), ("forest", ["desert", "tundra", "volcano"],
                                                                     ["forest"]))
        d = savefile.migrate(dict(V1_SAVE, version=6))
        self.assertEqual((d["biome"], d["biome_offers"], d["biomes_seen"]), ("plains", [], []))


class AutomationTests(unittest.TestCase):
    def test_foreman_upgrades_the_cheapest(self):
        g = row("farm", "mine")
        g.money = 1e6
        g.advance(10)
        self.assertEqual((g.slots[0]["lvl"], g.slots[1]["lvl"]), (1, 1))   # pas acheté
        g.perks["foreman"] = 1
        g.advance(4.9)
        self.assertEqual(g.slots[0]["lvl"], 1)
        g.advance(0.2)
        self.assertEqual((g.slots[0]["lvl"], g.slots[1]["lvl"]), (2, 1))   # la Ferme coûte moins cher
        g.perks["foreman"] = 3
        g.advance(5)
        self.assertEqual(g.stats["auto_upgrades"], 4)

    def test_foreman_respects_money_and_toggle(self):
        g = row("farm")
        g.perks["foreman"] = 5
        g.money = 0
        g.advance(5)
        self.assertEqual(g.slots[0]["lvl"], 1)
        g.money = 1e6
        g.auto["foreman"] = False
        g.advance(5)
        self.assertEqual(g.slots[0]["lvl"], 1)

    def test_architect_rebuilds_the_last_layout(self):
        g = row("farm", None, "saw", "farm", "mine")
        g.perks["architect"] = 1
        g.earn(1e7)
        g.rebirth()
        self.assertEqual(g.layout, ["farm", None, "saw", "farm", "mine"])
        self.assertEqual(g.layout_pending, {0, 2, 3, 4})
        g.money = 1e9
        g.build(3, "mine")                      # le joueur change d'avis sur la case 3
        g.advance(1)
        self.assertEqual([s["b"] if s else None for s in g.slots], ["farm", None, "saw", "mine", "mine"])
        self.assertEqual(g.layout_pending, set())
        g.sell(0)
        g.advance(1)
        self.assertIsNone(g.slots[0])           # une vente n'est pas annulée
        self.assertEqual(g.stats["auto_builds"], 3)

    def test_architect_waits_for_money(self):
        g = row("mine")
        g.perks["architect"] = 1
        g.earn(1e7)
        g.rebirth()
        g.money = 10
        g.advance(1)
        self.assertIsNone(g.slots[0])
        g.money = 1e6
        g.advance(1)
        self.assertEqual(g.slots[0]["b"], "mine")

    def test_empty_bar_does_not_erase_the_layout(self):
        g = row("farm", "saw")
        g.earn(1e7)
        g.rebirth()
        g.earn(1e9)
        g.rebirth()                             # aucune construction pendant cette partie
        self.assertEqual(g.layout[:2], ["farm", "saw"])

    def test_accountant_rebirths_at_threshold(self):
        g = Game()
        g.perks["accountant"] = 1
        g.stars_total = 100
        seen = []
        g.on("auto_rebirth", lambda game, gain, biome: seen.append((gain, biome)))
        g.run_earned = STAR_UNIT_FOR_TESTS * 99 ** 2       # 99 étoiles < 100 (ratio 1)
        g.advance(1)
        self.assertEqual(g.rebirths, 0)
        g.run_earned = STAR_UNIT_FOR_TESTS * 100 ** 2
        g.biome_offers = ["desert", "tundra", "forest"]
        g.auto["biome"] = "tundra"
        g.advance(1)
        self.assertEqual(g.rebirths, 1)
        self.assertEqual(g.biome, "tundra")
        self.assertEqual(seen[0][1], "tundra")
        self.assertIn("accountant_1", g.achievements)

    def test_accountant_minimum_and_fallback_biome(self):
        g = Game()
        g.perks["accountant"] = 1
        g.run_earned = STAR_UNIT_FOR_TESTS * 9 ** 2        # 9 étoiles : jamais moins de 10
        g.advance(1)
        self.assertEqual(g.rebirths, 0)
        g.run_earned = STAR_UNIT_FOR_TESTS * 10 ** 2
        g.biome_offers = ["desert", "volcano", "forest"]
        g.auto["biome"] = "tundra"                         # pas proposé : Plaine
        g.advance(1)
        self.assertEqual((g.rebirths, g.biome), (1, "plains"))

    def test_automation_saved(self):
        g = row("farm")
        g.auto["ratio"] = 5.0
        g.auto["foreman"] = False
        g.layout, g.layout_pending = ["farm", "saw"], {1}
        h = g.clone()
        self.assertEqual((h.auto["ratio"], h.auto["foreman"], h.layout, h.layout_pending),
                         (5.0, False, ["farm", "saw"], {1}))
        d = savefile.migrate(dict(V1_SAVE, version=7))
        self.assertEqual((d["auto"], d["layout"], d["layout_pending"]), ({}, [], []))


def veteran():
    """Une partie avancée : beaucoup d'étoiles, de bonus, de reliques et une carte."""
    g = with_card(Game(), "compost")
    g.stars, g.stars_total, g.rebirths = 50, 5000, 3
    g.perks = {"prod": 5, "land": 6, "start": 8, "foreman": 1}
    g.relics_total, g.relic_perks = 4, {"cosmos": 1}
    g.achievements = {"build_1": 1.0}
    return g


class ChallengeTests(unittest.TestCase):
    def test_start_is_a_first_day_run(self):
        g = veteran()
        g.run_earned = 0
        self.assertTrue(g.start_challenge("minimalist"))
        self.assertEqual(g.challenge["id"], "minimalist")
        self.assertEqual(g.mult(), 1.0)                 # étoiles, reliques, succès suspendus
        self.assertEqual(g.money, 10)                   # Capital suspendu
        self.assertEqual(len(g.slots), 5)               # Terrain suspendu
        self.assertEqual(g.card_value("boost", "farm"), 0)
        self.assertFalse(g.automation_on("foreman"))
        self.assertFalse(g.buy_perk("deal"))
        self.assertEqual(g.perks["land"], 6)            # rien n'est perdu pour autant
        self.assertFalse(g.start_challenge("zen"))      # un seul défi à la fois

    def test_start_with_pending_stars_is_a_rebirth(self):
        g = veteran()
        g.earn(1e7)
        g.start_challenge("hermit")
        self.assertEqual(g.stars_total, 5010)
        self.assertEqual(g.rebirths, 4)
        self.assertEqual(g.biome, "plains")

    def test_success_lifts_constraints_and_gives_reward(self):
        g = veteran()
        g.start_challenge("minimalist")
        self.assertEqual(g.max_slots(), 5)
        seen = []
        g.on("challenge_done", lambda game, cid: seen.append(cid))
        g.earn(1e9)
        g.advance(0.1)
        self.assertEqual(seen, ["minimalist"])
        self.assertIsNone(g.challenge)
        self.assertIn("minimalist", g.challenges_done)
        self.assertGreater(g.mult(), 1)                 # bonus revenus
        self.assertEqual(g.start_slots(), 5 + 6 + 1)    # récompense : +1 case de départ
        self.assertIn("challenge_1", g.achievements)

    def test_sprint_fails_after_the_time_limit(self):
        g = Game()
        g.start_challenge("sprint")
        failed = []
        g.on("challenge_failed", lambda game, cid, reason: failed.append(reason))
        g.advance(15 * 60 + 1)
        self.assertEqual(failed, ["temps écoulé"])
        self.assertNotIn("sprint", g.challenges_done)
        self.assertEqual(g.stats["challenges_failed"], 1)

    def test_rebirth_abandons(self):
        g = Game()
        g.start_challenge("poverty")
        g.run_earned = 1e7          # objectif atteint, mais renaître avant le contrôle abandonne
        g.rebirth()
        self.assertIsNone(g.challenge)
        self.assertNotIn("poverty", g.challenges_done)

    def test_constraints(self):
        g = Game()
        g.start_challenge("monoculture")
        g.money = 1e9
        self.assertTrue(g.build(0, "farm"))
        self.assertFalse(g.build(1, "saw"))
        self.assertTrue(g.build(1, "farm"))
        g = Game()
        g.start_challenge("builder")
        g.money = 1e9
        g.build(0, "farm")
        self.assertEqual(g.upgrade(0, 5), 0)
        g = Game()
        g.start_challenge("zen")
        self.assertEqual(g.click(), 0)
        g.build(0, "farm")
        g.coin_timer = 0
        g.tick_coin(1)
        self.assertIsNone(g.coin)
        g = Game()
        g.start_challenge("hermit")
        g.money = 1e9
        g.build(0, "farm")
        g.build(1, "saw")
        self.assertEqual(g.adjacency(0), [])
        g = Game()
        g.start_challenge("poverty")
        self.assertAlmostEqual(g.mult(), 0.1)

    def test_polluter_goal_needs_four_pairs(self):
        from tycoon.challenges import CHMAP as CH
        g = row_t("farm", "factory", "farm", "factory", "farm", "factory", "factory", "farm")
        g.run_earned = 2e9
        self.assertTrue(CH["polluter"]["goal"](g))
        g = row_t("farm", "factory", "farm", "factory", "mine", "factory")
        g.run_earned = 2e9
        self.assertFalse(CH["polluter"]["goal"](g))

    def test_rewards(self):
        g = row("farm", "farm", "factory")
        g.challenges_done = {k: 1.0 for k in ("monoculture", "polluter", "hermit", "builder", "zen", "sprint")}
        self.assertAlmostEqual(g.adjacency_mult(0), 1 + 0.35 * 1.1)
        self.assertAlmostEqual(dict(g.adjacency(1))["Pollution"], -0.15 * 1.1)
        self.assertAlmostEqual(g.build_cost("mine"), Game().build_cost("mine") * 0.9)
        self.assertEqual(g.offline_cap(), 10 * 3600)
        g.coin = {"slot": 0, "left": 5}
        g.collect_coin(0, "frenzy")
        self.assertEqual(g.buffs["frenzy"], 45)
        h = row("farm")
        base = h.income()
        h.challenges_done = {"poverty": 1.0}
        self.assertAlmostEqual(h.income(), base * 1.25)

    def test_challenge_saved_and_migrated(self):
        g = Game()
        g.start_challenge("sprint")
        g.advance(60)
        g.challenges_done = {"zen": 5.0}
        h = g.clone()
        self.assertEqual(h.challenge["id"], "sprint")
        self.assertAlmostEqual(h.challenge["time"], 60)
        self.assertEqual(h.challenges_done, {"zen": 5.0})
        d = savefile.migrate(dict(V1_SAVE, version=8))
        self.assertEqual((d["challenge"], d["challenges_done"]), (None, {}))


def fresh():
    g = Game()
    g.PROGRESSIVE = True
    return g


class ProgressionTests(unittest.TestCase):
    def test_new_game_has_everything_hidden(self):
        g = fresh()
        for fid in ("achievements", "coins", "cards", "biomes", "challenges", "transcend", "guide"):
            self.assertFalse(g.feature(fid), fid)
        self.assertFalse(g.perk_available("foreman"))
        self.assertTrue(g.perk_available("prod"))

    def test_unlocks_follow_the_milestones(self):
        g = fresh()
        seen = []
        g.on("unlock", lambda game, fid: seen.append(fid))
        g.build(0, "farm")
        self.assertEqual(seen, [])
        g.earn(2500)
        g.advance(1.1)
        self.assertEqual(seen, ["achievements"])
        g.earn(1e4)
        g.advance(1.1)
        self.assertIn("coins", seen)
        g.money = 1e6
        g.build(1, "saw")
        self.assertIn("guide", seen)
        g.earn(1e7)
        g.rebirth()
        self.assertTrue(g.feature("cards"))
        self.assertFalse(g.feature("biomes"))
        for _ in range(4):
            g.earn(1e9)
            g.rebirth()
        self.assertTrue(all(g.feature(f) for f in ("biomes", "perks2", "challenges", "foreman",
                                                     "architect", "accountant")))

    def test_locked_features_are_blocked(self):
        g = fresh()
        g.build(0, "farm")
        g.coin_timer = 0
        g.tick_coin(1)
        self.assertIsNone(g.coin)                       # pas de pièce avant le déblocage
        g.stars = 1000
        self.assertFalse(g.buy_perk("foreman"))
        self.assertTrue(g.buy_perk("prod"))
        self.assertFalse(g.start_challenge("zen"))
        g.earn(1e7)
        g.biome_offers = ["desert", "tundra", "forest"]
        g.rebirth("desert")
        self.assertEqual(g.biome, "plains")             # biomes pas encore débloqués

    def test_coin_chest_before_cards_becomes_jackpot(self):
        g = fresh()
        g.slots[0] = {"b": "farm", "lvl": 1, "spent": 0}
        g.coin = {"slot": 0, "left": 5}
        self.assertEqual(g.collect_coin(0, "chest")["effect"], "jackpot")

    def test_old_save_unlocks_retroactively(self):
        g = fresh()
        g.from_dict(savefile.migrate(json.loads(json.dumps(V1_SAVE))))
        self.assertEqual(g.unlocked, {})
        new = g.check_unlocks()
        self.assertTrue({"achievements", "coins", "cards", "evolutions"} <= set(new))
        self.assertFalse(g.feature("challenges"))       # seulement 2 renaissances

    def test_progress_is_saved(self):
        g = fresh()
        g.earn(5000)
        g.check_unlocks()
        g.hints_done = ["build", "upgrade"]
        h = g.clone()
        h.PROGRESSIVE = True
        self.assertTrue(h.feature("achievements"))
        self.assertEqual(h.hints_done, ["build", "upgrade"])
        d = savefile.migrate(dict(V1_SAVE, version=9))
        self.assertEqual((d["unlocked"], d["hints_done"]), ({}, []))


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
        self.assertEqual(g.achievements, {})
        self.assertEqual(data["stats"]["best_sold_level"], 0)
        self.assertEqual((g.stars, g.stars_total, g.rebirths), (3406, 15078, 2))
        self.assertEqual(g.perks["prod"], 13)
        self.assertEqual(len(g.slots), 7)
        self.assertEqual(g.slots[5]["lvl"], 55)

    def test_v4_save_gets_a_chest_per_achievement(self):
        old = dict(V1_SAVE, version=4, achievements={"build_1": 1.0, "earn_1e+03": 2.0, "level_10": 3.0})
        d = savefile.migrate(json.loads(json.dumps(old)))
        self.assertEqual(d["chests"], 3)
        self.assertEqual((d["cards"], d["equipped"], d["fragments"]), ({}, [], 0))

    def test_cards_roundtrip(self):
        g = with_card(Game(), "bridge")
        g.chests, g.fragments, g.pity = 4, 33, 7
        savefile.write_save(g.to_dict())
        h = Game()
        h.from_dict(savefile.load_save())
        self.assertEqual((h.cards, h.equipped, h.chests, h.fragments, h.pity),
                         ({"bridge": 1}, ["bridge"], 4, 33, 7))

    def test_backups_are_rotated(self):
        self.assertIsNone(savefile.backup_save())      # rien à copier
        savefile.write_save(Game().to_dict())
        for _ in range(savefile.BACKUPS_KEPT + 3):
            savefile.backup_save("test")
        files = os.listdir(savefile.backups_dir())
        self.assertEqual(len(files), savefile.BACKUPS_KEPT)

    def test_export_import_roundtrip(self):
        g = layout_game()
        g.challenges_done = {"zen": 1.0}
        text = savefile.export_text(g.to_dict())
        self.assertTrue(text.startswith("TT1:"))
        self.assertLess(len(text), 2000)
        h = Game()
        h.from_dict(savefile.import_text("  " + text + "\n"))
        self.assertAlmostEqual(h.income(), g.income())
        self.assertEqual(h.challenges_done, {"zen": 1.0})

    def test_import_rejects_garbage(self):
        for bad in ("", "bonjour", "TT1:pas-du-base64", "TT1:" + "QUJD"):
            with self.assertRaises(ValueError):
                savefile.import_text(bad)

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
