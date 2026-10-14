"""Défis ⚔ : parties à contraintes, récompensées une seule fois par un bonus permanent.

Pendant un défi on repart « comme au premier jour » : étoiles, reliques, succès, cartes et bonus
d'étoiles sont suspendus (sinon la fin de partie les rendrait triviaux). Réussir lève les contraintes
et la partie continue normalement ; abandonner (ou renaître) ne rapporte rien.

Champs : id, icon, name, rule (contrainte), goal_text, target (gains à atteindre, sert aussi à la
barre de progression), goal(game) -> bool (par défaut : gains >= target), reward (texte),
time_limit (secondes, optionnel). Les contraintes et les récompenses sont appliquées dans game.py.
Objectifs calibrés avec tools/simulate_challenges.py : le bot met de 15 à 80 min, un joueur qui
clique, ramasse les pièces et place bien ses bâtiments fait mieux.
"""


def _farm_factory_pairs(g):
    """Nombre d'Usines posées à côté d'au moins une Ferme (familles, formes évoluées comprises)."""
    sl = g.slots
    n = 0
    for i, s in enumerate(sl):
        if s and s["b"] == "factory" and any(
                0 <= j < len(sl) and sl[j] and sl[j]["b"] == "farm" for j in (i - 1, i + 1)):
            n += 1
    return n


CHALLENGES = [
    dict(id="minimalist", icon="🤏", name="Minimaliste", rule="5 cases maximum",
         goal_text="Gagner 1B", target=1e9,
         reward="+1 case au départ de chaque partie"),
    dict(id="monoculture", icon="🌾", name="Monoculture", rule="Un seul type de bâtiment à la fois",
         goal_text="Gagner 10M", target=1e7,
         reward="Voisins du même type : +10 %"),
    dict(id="zen", icon="🧘", name="Zen", rule="Ni clics sur l'argent ni pièces dorées",
         goal_text="Gagner 100B", target=1e11,
         reward="+2 h de gains hors-ligne max"),
    dict(id="sprint", icon="⏱", name="Sprint", rule="15 minutes, pas une de plus", time_limit=15 * 60,
         goal_text="Gagner 100M", target=1e8,
         reward="Frénésie : +50 % de durée"),
    dict(id="polluter", icon="🏭", name="Pollueur", rule="4 Usines collées à une Ferme",
         goal_text="Gagner 1B (avec les 4 Usines en place)",
         target=1e9, goal=lambda g: g.run_earned >= 1e9 and _farm_factory_pairs(g) >= 4,
         reward="Pollution réduite de moitié"),
    dict(id="builder", icon="🧱", name="Sans améliorations", rule="Tout reste au niveau 1",
         goal_text="Gagner 100M", target=1e8,
         reward="Constructions −10 %"),
    dict(id="hermit", icon="🏚", name="Ermite", rule="Aucun effet de voisinage",
         goal_text="Gagner 10B", target=1e10,
         reward="Effets de voisinage +10 %"),
    dict(id="poverty", icon="🥀", name="Disette", rule="Revenus divisés par 10",
         goal_text="Gagner 1M", target=1e6,
         reward="Revenus +25 %"),
]
for _c in CHALLENGES:
    _c.setdefault("goal", lambda g, t=_c["target"]: g.run_earned >= t)
CHMAP = {c["id"]: c for c in CHALLENGES}
assert len(CHMAP) == len(CHALLENGES), "identifiants de défis en double"
