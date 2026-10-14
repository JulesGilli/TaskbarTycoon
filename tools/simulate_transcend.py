#!/usr/bin/env python3
"""
Combien de temps faut-il pour revenir à TRANSCEND_MIN étoiles après une transcendance ?
Le bot renaît dès qu'il peut doubler ses étoiles et dépense tout dans la boutique d'étoiles.

    python tools/simulate_transcend.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import simulate  # noqa: E402
from tycoon.content import PERKS, TRANSCEND_MIN  # noqa: E402
from tycoon.game import Game  # noqa: E402
from tycoon.util import fmt  # noqa: E402


def spend(g):
    bought = True
    while bought:
        bought = False
        for p in sorted((p["id"] for p in PERKS), key=g.perk_cost):
            if g.buy_perk(p):
                bought = True


def run(label, relic_perks, relics_total, kept_perks=None, limit_h=200):
    g = Game()
    g.relics_total = relics_total
    g.relic_perks = dict(relic_perks)
    g.transcendences = 1
    if kept_perks:
        g.perks = dict(kept_perks)
        g.slots = [None] * (5 + g.perk("land"))
        g.money = g.start_money()
    t = 0
    log = []
    while g.transcend_stars() < TRANSCEND_MIN and t < limit_h * 3600:
        dt, _ = simulate.play_run(g, max(8, g.stars_total))
        t += dt
        g.rebirth()
        spend(g)
        log.append(f"{t / 3600:.1f}h:{fmt(g.stars_total)}")
    print(f"{label}: {t / 3600:.1f} h, {g.rebirths} renaissances -> {fmt(g.stars_total)} étoiles | "
          + " ".join(log[:10]))


if __name__ == "__main__":
    simulate.MAX_RUN = 48 * 3600
    run("4 reliques : cosmos + héritage + horizon", {"cosmos": 1, "heritage": 1, "horizon": 1}, 4,
        kept_perks={"land": 6, "start": 8, "deal": 10, "click": 10, "offline": 5})
    run("4 reliques : cosmos x2", {"cosmos": 2}, 4)
    run("14 reliques : cosmos x3 + écho", {"cosmos": 3, "echo": 1}, 14)
