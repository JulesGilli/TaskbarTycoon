#!/usr/bin/env python3
"""
Simulateur d'équilibrage : un bot glouton joue plusieurs parties d'affilée
(achat le plus rentable en revenu/coût, renaissance, bonus d'étoiles) et affiche
le temps nécessaire pour chaque étape. Ne touche pas à la vraie sauvegarde.

    python tools/simulate.py              # 3 parties
    python tools/simulate.py --runs 5

Limite connue : le bot compare seulement revenu/coût immédiat, il finit souvent avec une seule
sorte de bâtiment et n'exploite pas le voisinage. Il mesure le rythme du début, pas le puzzle.
"""
import argparse
import copy
import os
import sys

ROOT = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
sys.path.insert(0, ROOT)

from tycoon.content import BUILDINGS  # noqa: E402
from tycoon.game import Game  # noqa: E402
from tycoon.util import fmt  # noqa: E402

Game.PROGRESSIVE = False      # on mesure l'équilibrage des mécaniques, pas le rythme des déblocages

STEP = 10                     # secondes simulées entre deux décisions
MAX_RUN = 24 * 3600           # durée max d'une partie
PERK_ORDER = ["prod", "land", "start", "prod", "deal", "prod", "click", "land", "prod"]


def best_action(g):
    base = g.income()
    opts = []
    for i, s in enumerate(g.slots):
        if s is None:
            for b in BUILDINGS:
                c = g.build_cost(b["id"])
                if c <= g.money * 20:
                    h = copy.deepcopy(g)
                    h.money = 1e300
                    h.build(i, b["id"])
                    opts.append(((h.income() - base) / c, c, ("build", i, b["id"])))
        else:
            c = g.upgrade_cost(s)
            h = copy.deepcopy(g)
            h.money = 1e300
            h.upgrade(i)
            opts.append(((h.income() - base) / c, c, ("upgrade", i)))
    if len(g.slots) < g.max_slots():
        ratio = base / len(g.slots) / g.slot_cost() if all(g.slots) else 0
        opts.append((ratio, g.slot_cost(), ("slot",)))
    return max(opts) if opts else None


def play_run(g, target_stars):
    t = 0
    marks = {}
    while g.stars_gain() < target_stars and t < MAX_RUN:
        o = best_action(g)
        if o and g.money >= o[1]:
            a = o[2]
            if a[0] == "build":
                g.build(a[1], a[2])
            elif a[0] == "upgrade":
                g.upgrade(a[1])
            else:
                g.buy_slot()
            continue
        g.earn(g.income() * STEP)
        t += STEP
        for th in (1e3, 1e5, 1e6, 1e9):
            if g.run_earned >= th and th not in marks:
                marks[th] = t
    return t, marks


def main():
    ap = argparse.ArgumentParser()
    ap.add_argument("--runs", type=int, default=3)
    args = ap.parse_args()

    g = Game()
    for run in range(args.runs):
        target = 8 + run * 12
        t, marks = play_run(g, target)
        ms = ", ".join(f"{fmt(k)} à {v / 60:.0f} min" for k, v in marks.items())
        print(f"Partie {run + 1}: {t / 60:.0f} min -> +{g.stars_gain()} étoiles, "
              f"{fmt(g.income())}/s, {len(g.slots)} cases | {ms}")
        g.rebirth()
        for p in PERK_ORDER:
            g.buy_perk(p)


if __name__ == "__main__":
    main()
