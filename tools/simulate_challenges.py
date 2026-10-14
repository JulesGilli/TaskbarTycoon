#!/usr/bin/env python3
"""
Combien de temps le bot glouton met-il pour réussir chaque défi (conditions « premier jour ») ?
Le bot ne joue pas « intelligemment » (pas de placement réfléchi, pas de clics) : un humain fera
mieux, surtout pour le Pollueur, que le bot ne sait pas viser.

    python tools/simulate_challenges.py
"""
import os
import sys

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))
sys.path.insert(0, os.path.dirname(os.path.abspath(__file__)))

import simulate  # noqa: E402
from tycoon.challenges import CHALLENGES  # noqa: E402
from tycoon.content import BUILDINGS  # noqa: E402
from tycoon.game import Game  # noqa: E402
from tycoon.util import fmt, fmt_time  # noqa: E402

CAP = 4 * 3600


def best_action(g):
    """Comme simulate.best_action, plus « vendre un bâtiment pour en poser un meilleur »."""
    best = simulate.best_action(g)
    base = g.income()
    for i, s in enumerate(g.slots):
        if not s:
            continue
        for b in BUILDINGS:
            if b["id"] == s["b"] or not g.building_unlocked(b["id"]):
                continue
            h = g.clone()
            h.sell(i)
            cost = h.build_cost(b["id"])
            if cost > g.money * 20:
                continue
            h.money = 1e300
            if not h.build(i, b["id"]):         # refusé par le défi (Monoculture...)
                continue
            net = cost - g.sell_value(i)
            gain = h.income() - base
            if net > 0 and gain > 0 and (best is None or gain / net > best[0]):
                best = (gain / net, net, ("replace", i, b["id"]))
    return best


def run(cid):
    g = Game()
    g.start_challenge(cid)
    t = 0
    while g.challenge and t < CAP:
        o = best_action(g)
        if o and g.money >= o[1]:
            before = (g.money, len(g.slots), [s and (s["b"], s["lvl"]) for s in g.slots])
            a = o[2]
            if a[0] == "build":
                g.build(a[1], a[2])
            elif a[0] == "upgrade":
                g.upgrade(a[1])
            elif a[0] == "replace":
                g.sell(a[1])
                g.build(a[1], a[2])
            else:
                g.buy_slot()
            if (g.money, len(g.slots), [s and (s["b"], s["lvl"]) for s in g.slots]) != before:
                continue                     # l'action a marché : on en cherche une autre
        g.advance(simulate.STEP)
        t += simulate.STEP
    if cid in g.challenges_done:
        return f"réussi en {fmt_time(t)}"
    return f"échoué ({fmt(g.run_earned)} gagnés en {fmt_time(t)})"


if __name__ == "__main__":
    for c in CHALLENGES:
        print(f"{c['icon']} {c['name']:22s} {c['goal_text']:45s} -> {run(c['id'])}")
