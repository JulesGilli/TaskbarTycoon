"""Progression : les systèmes du jeu se dévoilent petit à petit, et un tutoriel guide les débuts.

FEATURES : chaque fonctionnalité a une condition de déblocage ; tant qu'elle n'est pas débloquée,
elle est cachée de l'interface (et bloquée dans la logique quand c'est utile). Une annonce
« ✨ Nouveau » l'explique en une phrase au moment où elle apparaît.

HINTS : bulles du tutoriel. La première bulle non terminée dont la condition `show` est vraie
s'affiche ; elle disparaît quand `done` devient vraie (ou au bout de `timeout` secondes).
"""


def _rebirths(n):
    return lambda g: g.stats["rebirths_total"] >= n or g.transcendences > 0


def _types_built(g):
    return len({s["b"] for s in g.slots if s})


def _has_village(g):
    sl = g.slots
    return any(sl[i] and sl[i + 1] and {sl[i]["b"], sl[i + 1]["b"]} == {"farm", "saw"}
               for i in range(len(sl) - 1))


FEATURES = [
    dict(id="achievements", icon="🏆", name="Succès", tab="ach",
         desc="Chaque succès donne +2 % de revenus pour toujours (onglet 🏆 du panneau ⭐).",
         cond=lambda g: g.total_earned >= 2e3),
    dict(id="guide", icon="📖", name="Guide des voisins",
         desc="Deux bâtiments côte à côte s'aident ou se gênent : le guide liste tout (clic droit sur ⋮).",
         cond=lambda g: _types_built(g) >= 2 or g.stats["rebirths_total"] > 0),
    dict(id="coins", icon="🪙", name="Pièces dorées",
         desc="De temps en temps, une pièce apparaît sur un bâtiment : clique-la avant qu'elle ne file !",
         cond=lambda g: g.total_earned >= 1e4),
    dict(id="cards", icon="🎴", name="Coffres et cartes", tab="cards",
         desc="Succès et renaissances donnent des coffres de cartes qui changent les règles du jeu.",
         cond=_rebirths(1)),
    dict(id="perks2", icon="💤", name="Nouveaux bonus d'étoiles", tab="rebirth",
         desc="Sommeil (hors-ligne) et Chance (pièces dorées) rejoignent la boutique d'étoiles.",
         cond=_rebirths(2)),
    dict(id="biomes", icon="🧭", name="Biomes", tab="rebirth",
         desc="À chaque renaissance, choisis le biome de ta prochaine partie : un avantage, un inconvénient.",
         cond=_rebirths(2)),
    dict(id="challenges", icon="⚔", name="Défis", tab="chal",
         desc="Des parties à contraintes qui rapportent des bonus définitifs.",
         cond=_rebirths(3)),
    dict(id="foreman", icon="👷", name="Contremaître", tab="rebirth",
         desc="Un automate qui améliore tes bâtiments tout seul (boutique d'étoiles).",
         cond=_rebirths(3)),
    dict(id="architect", icon="📋", name="Architecte", tab="rebirth",
         desc="Un automate qui reconstruit ta disposition après chaque renaissance.",
         cond=_rebirths(4)),
    dict(id="accountant", icon="🧮", name="Comptable", tab="rebirth",
         desc="Un automate qui renaît pour toi quand ça vaut le coup.",
         cond=_rebirths(5)),
    dict(id="evolutions", icon="🦋", name="Évolutions",
         desc="Un bâtiment niveau 50 peut évoluer : revenu x10 et nouvelles règles (Ctrl+clic ou clic droit).",
         cond=lambda g: g.stats["max_level"] >= 50),
    dict(id="transcend", icon="🌌", name="Transcendance", tab="transcend",
         desc="Une renaissance plus profonde qui rapporte des reliques (possible dès 1M d'étoiles).",
         cond=lambda g: g.transcend_stars() >= 2.5e5 or g.transcendences > 0),
]
FMAP = {f["id"]: f for f in FEATURES}
assert len(FMAP) == len(FEATURES), "identifiants de déblocages en double"

# Bonus d'étoiles cachés tant que leur fonctionnalité n'est pas débloquée
PERK_UNLOCK = {"offline": "perks2", "luck": "perks2",
               "foreman": "foreman", "architect": "architect", "accountant": "accountant"}
# Onglets du panneau ⭐ : l'onglet Étoiles est toujours là
TAB_UNLOCK = {"transcend": "transcend", "ach": "achievements", "cards": "cards", "chal": "challenges"}

HINTS = [
    dict(id="build", anchor="empty",
         text="👋  Bienvenue ! Clique sur une case vide pour construire une 🌾 Ferme.",
         show=lambda g: True, done=lambda g: g.stats["buildings_built"] >= 1),
    dict(id="upgrade", anchor="building",
         text="Clique sur ta Ferme pour l'améliorer. Le point vert = amélioration payable.",
         show=lambda g: g.stats["buildings_built"] >= 1, done=lambda g: g.stats["upgrades"] >= 3),
    dict(id="click", anchor="money", timeout=25,
         text="Astuce : clique sur ton argent pour gagner un petit bonus.",
         show=lambda g: g.stats["upgrades"] >= 3, done=lambda g: g.stats["clicks"] >= 3),
    dict(id="village", anchor="empty", timeout=90,
         text="Pose une 🪓 Scierie juste à côté d'une Ferme : « Village », +40 % aux deux !",
         show=lambda g: g.stats["upgrades"] >= 3 and g.money >= g.build_cost("saw") * 0.6 and not all(g.slots),
         done=_has_village),
    dict(id="slot", anchor="plus", timeout=60,
         text="Toutes tes cases sont prises : achète-en une nouvelle avec le bouton ⊞.",
         show=lambda g: all(g.slots) and len(g.slots) < g.max_slots() and g.money >= g.slot_cost() * 0.5,
         done=lambda g: g.stats["slots_bought"] >= 1),
    dict(id="rebirth", anchor="star",
         text="⭐  Ta première renaissance est prête : clique sur l'étoile !",
         show=lambda g: g.stars_gain() >= 1, done=lambda g: g.stats["rebirths_total"] >= 1),
    dict(id="shop", anchor="star",
         text="Ouvre l'étoile ⭐ et dépense tes étoiles : ⚡ Productivité est un bon début.",
         show=lambda g: g.stars >= 1 and g.stats["rebirths_total"] >= 1,
         done=lambda g: g.stats["perks_bought"] >= 1),
]
HMAP = {h["id"]: h for h in HINTS}
