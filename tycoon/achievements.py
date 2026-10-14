"""Succès 🏆 : chacun débloqué donne ACH_BONUS de revenus en plus, pour toujours.

Chaque succès : id, cat, icon, name, desc, cond(game) -> bool, et secret=True pour le cacher
tant qu'il n'est pas débloqué. Les conditions sont vérifiées après chaque action et chaque seconde.
"""
import time

from .cards import CARDS, CMAP
from .challenges import CHALLENGES
from .content import BIOMES, BMAP, BUILDINGS, EVOLUTIONS, FORMS, PMAP
from .util import fmt

ACH_BONUS = 0.02

CATEGORIES = ["Fortune", "Revenu", "Construction", "Niveaux", "Évolutions", "Voisinage", "Renaissance", "Biomes",
              "Transcendance", "Boutiques", "Automatisation", "Défis", "Clics", "Pièces", "Cartes", "Temps",
              "Secrets"]

BASE_TYPES = [b["id"] for b in BUILDINGS if not b.get("transcend")]
COSMIC_TYPES = [b["id"] for b in BUILDINGS if b.get("transcend")]


# ----- aides pour les conditions -----
def _present(g):
    return {s["b"] for s in g.slots if s}


def _has_pair(g, a, b):
    sl = g.slots
    return any(sl[i] and sl[i + 1] and {sl[i]["b"], sl[i + 1]["b"]} == {a, b} for i in range(len(sl) - 1))


def _longest_run(g, ok):
    best = cur = 0
    prev = None
    for s in g.slots:
        if s and ok(s["b"]) and s["b"] == prev:
            cur += 1
        elif s and ok(s["b"]):
            cur = 1
        else:
            cur = 0
        prev = s["b"] if s else None
        best = max(best, cur)
    return best


def _harmony(g):
    built = [i for i, s in enumerate(g.slots) if s]
    return (len(built) >= 8 and len(_present(g)) >= 4
            and all(g.adjacency_mult(i) >= 1 for i in built))


def _best_income(g):
    return max(g.stats.get("best_income") or 0, g.income())


def _stars_ever(g, n):
    # Une transcendance remet les étoiles à zéro : l'avoir faite prouve qu'on a eu 1M étoiles.
    return g.stars_total >= n or g.transcendences > 0


ACHIEVEMENTS = []


def _add(cat, icon, aid, name, desc, cond, secret=False):
    ACHIEVEMENTS.append(dict(id=aid, cat=cat, icon=icon, name=name, desc=desc, cond=cond, secret=secret))


# Fortune : gains totaux, toutes parties confondues
for v, name in [(1e3, "Premier pécule"), (1e6, "Millionnaire"), (1e9, "Milliardaire"), (1e12, "Magnat"),
                (1e15, "Empire"), (1e18, "Hégémonie"), (1e21, "Fortune galactique"),
                (1e24, "Au-delà des chiffres"), (1e27, "Infini comptable")]:
    _add("Fortune", "💰", f"earn_{v:.0e}", name, f"Gagner {fmt(v)} au total",
         lambda g, v=v: g.total_earned >= v)

# Revenu
for v, name in [(100, "Ça tourne"), (1e6, "Machine à sous"), (1e12, "Flux tendu"),
                (1e18, "Torrent"), (1e24, "Déluge")]:
    _add("Revenu", "📈", f"income_{v:.0e}", name, f"Atteindre {fmt(v)}/s",
         lambda g, v=v: _best_income(g) >= v)

# Construction
_add("Construction", "🏗", "build_1", "Premier coup de pioche", "Construire un bâtiment",
     lambda g: g.stats["buildings_built"] >= 1)
_add("Construction", "🏗", "build_50", "Bâtisseur", "Construire 50 bâtiments",
     lambda g: g.stats["buildings_built"] >= 50)
_add("Construction", "🏗", "build_250", "Urbaniste", "Construire 250 bâtiments",
     lambda g: g.stats["buildings_built"] >= 250)
_add("Construction", "🧱", "full_bar", "Barre pleine", "Remplir 16 cases ou plus",
     lambda g: len(g.slots) >= 16 and all(g.slots))
_add("Construction", "🏙", "all_base", "Ville complète", "Avoir les 9 bâtiments de base en même temps",
     lambda g: set(BASE_TYPES) <= _present(g))
_add("Construction", "🌌", "all_cosmic", "Cosmos complet", "Avoir les 3 bâtiments cosmiques en même temps",
     lambda g: set(COSMIC_TYPES) <= _present(g))

# Niveaux
for v, name in [(10, "Premier palier"), (25, "Spécialisation"), (50, "Maîtrise"), (100, "Légende"),
                (200, "Mythe")]:
    _add("Niveaux", "⬆", f"level_{v}", name, f"Monter un bâtiment au niveau {v}",
         lambda g, v=v: g.stats["max_level"] >= v)

# Évolutions
_add("Évolutions", "🦋", "evo_1", "Métamorphose", "Faire évoluer un bâtiment",
     lambda g: g.stats["evolutions"] >= 1)
_add("Évolutions", "🦋", "evo_tier2", "Apogée", "Atteindre la 2ᵉ évolution d'un bâtiment",
     lambda g: any(FORMS[f]["tier"] >= 2 for f in g.forms_seen))
_add("Évolutions", "🧬", "evo_25", "Darwin", "Faire 25 évolutions", lambda g: g.stats["evolutions"] >= 25)
_add("Évolutions", "📖", "evo_all", "Bestiaire", "Découvrir les 18 formes évoluées",
     lambda g: len(g.forms_seen) >= sum(len(v) for v in EVOLUTIONS.values()))

# Voisinage
_add("Voisinage", "🤝", "pair_village", "Village", f"Poser une {BMAP['farm']['name']} à côté d'une Scierie",
     lambda g: _has_pair(g, "farm", "saw"))
_add("Voisinage", "🤝", "pair_industry", "Industrie", "Poser une Usine à côté d'une Mine",
     lambda g: _has_pair(g, "factory", "mine"))
_add("Voisinage", "🤝", "pair_supply", "Ravitaillement", "Poser une Forge stellaire à côté d'un Spatioport",
     lambda g: _has_pair(g, "star", "port"))
_add("Voisinage", "🎼", "conductor", "Chef d'orchestre", "Un bâtiment avec +100 % de voisinage ou plus",
     lambda g: any(s and g.adjacency_mult(i) >= 2 for i, s in enumerate(g.slots)))
_add("Voisinage", "☯", "harmony", "Harmonie", "8 bâtiments de 4 types ou plus, aucun gêné",
     _harmony)
_add("Voisinage", "⛓", "chain", "Chaîne", "6 bâtiments identiques d'affilée (qui s'entraident)",
     lambda g: _longest_run(g, lambda b: sum(p for _, p in g.neighbor_effects(b, b)) > 0) >= 6)

# Renaissance
for v, name in [(1, "Renouveau"), (5, "Habitué"), (10, "Phénix"), (25, "Éternel retour")]:
    _add("Renaissance", "⭐", f"rebirth_{v}", name, f"Renaître {v} fois" if v > 1 else "Renaître une fois",
         lambda g, v=v: g.stats["rebirths_total"] >= v)
_add("Renaissance", "✨", "stars_1k", "Constellation", "Gagner 1K étoiles", lambda g: _stars_ever(g, 1e3))
_add("Renaissance", "✨", "stars_1m", "Galaxie", "Gagner 1M étoiles", lambda g: _stars_ever(g, 1e6))
_add("Renaissance", "⚡", "fast_rebirth", "Course contre la montre", "Renaître après moins de 10 min de partie",
     lambda g: g.stats["fastest_rebirth"] is not None and g.stats["fastest_rebirth"] < 600)

# Biomes
_EARTH_BIOMES = [b["id"] for b in BIOMES if b["id"] != "plains" and not b.get("transcend")]
_add("Biomes", "🧭", "biome_1", "Dépaysement", "Jouer une partie hors de la Plaine",
     lambda g: len(g.biomes_seen) >= 1)
_add("Biomes", "🧭", "biome_4", "Explorateur", "Jouer dans 4 biomes différents",
     lambda g: len(g.biomes_seen) >= 4)
_add("Biomes", "🌍", "biome_all", "Globe-trotter", f"Jouer dans les {len(_EARTH_BIOMES)} biomes terrestres",
     lambda g: set(_EARTH_BIOMES) <= set(g.biomes_seen))
_add("Biomes", "🌌", "biome_rift", "Au bord du vide", "Jouer dans la Faille cosmique",
     lambda g: "rift" in g.biomes_seen)
_add("Biomes", "🏝", "archipelago_full", "Île paradisiaque", "Remplir les 10 cases de l'Archipel",
     lambda g: g.biome == "archipelago" and len(g.slots) >= 10 and all(g.slots))

# Transcendance
_add("Transcendance", "🌌", "transcend_1", "Au-delà", "Transcender une fois",
     lambda g: g.transcendences >= 1)
_add("Transcendance", "🌌", "transcend_3", "Voyageur cosmique", "Transcender 3 fois",
     lambda g: g.transcendences >= 3)
_add("Transcendance", "◆", "relics_10", "Reliquaire", "Gagner 10 reliques", lambda g: g.relics_total >= 10)
_add("Transcendance", "◆", "relics_50", "Trésor des anciens", "Gagner 50 reliques",
     lambda g: g.relics_total >= 50)
_add("Transcendance", "📜", "relic_perk", "Premier vœu", "Acheter un bonus de relique",
     lambda g: sum(g.relic_perks.values()) >= 1)

# Boutiques
_add("Boutiques", "🛒", "perk_max_1", "Spécialiste", "Mettre un bonus d'étoiles au maximum",
     lambda g: any(g.perk_maxed(p) for p in PMAP))
_add("Boutiques", "🛒", "perk_max_all", "Collectionneur",
     "Mettre au maximum tous les bonus d'étoiles qui en ont un",
     lambda g: all(g.perk_maxed(p) for p, d in PMAP.items() if d["max"]))
_add("Boutiques", "⚡", "prod_20", "Productif", "Productivité niveau 20", lambda g: g.perk("prod") >= 20)

# Automatisation
_AUTOMATA = ("foreman", "architect", "accountant")
_add("Automatisation", "🤖", "auto_1", "Premier employé", "Acheter un automate",
     lambda g: any(g.perk(a) for a in _AUTOMATA))
_add("Automatisation", "🤖", "auto_all", "Usine à gaz", "Posséder les 3 automates en même temps",
     lambda g: all(g.perk(a) for a in _AUTOMATA))
_add("Automatisation", "👷", "foreman_1000", "Contremaître zélé", "1 000 améliorations automatiques",
     lambda g: g.stats["auto_upgrades"] >= 1000)
_add("Automatisation", "📋", "architect_100", "Copier-coller", "100 bâtiments reconstruits par l'Architecte",
     lambda g: g.stats["auto_builds"] >= 100)
_add("Automatisation", "🧮", "accountant_1", "Pilote automatique", "Laisser le Comptable renaître pour toi",
     lambda g: g.stats["auto_rebirths"] >= 1)

# Défis
_add("Défis", "⚔", "challenge_1", "Gladiateur", "Réussir un défi", lambda g: len(g.challenges_done) >= 1)
_add("Défis", "⚔", "challenge_4", "Champion", "Réussir 4 défis", lambda g: len(g.challenges_done) >= 4)
_add("Défis", "👑", "challenge_all", "Invaincu", f"Réussir les {len(CHALLENGES)} défis",
     lambda g: len(g.challenges_done) >= len(CHALLENGES))

# Clics
for v, name in [(100, "Cliqueur"), (1000, "Index d'acier"), (10000, "Tendinite")]:
    _add("Clics", "👆", f"clicks_{v}", name, f"Cliquer {fmt(v)} fois sur l'argent",
         lambda g, v=v: g.stats["clicks"] >= v)

# Pièces dorées
for v, name in [(1, "Chercheur d'or"), (25, "Orpailleur"), (100, "Midas")]:
    _add("Pièces", "🪙", f"coins_{v}", name,
         "Ramasser une pièce dorée" if v == 1 else f"Ramasser {v} pièces dorées",
         lambda g, v=v: g.stats["coins_clicked"] >= v)
_add("Pièces", "🔥", "frenzy", "Frénésie", "Profiter d'une Frénésie", lambda g: g.stats["frenzies"] >= 1)

# Cartes
_add("Cartes", "🎴", "card_1", "Premier plan", "Obtenir une carte", lambda g: len(g.cards) >= 1)
_add("Cartes", "🎴", "card_10", "Archiviste", "Obtenir 10 cartes différentes", lambda g: len(g.cards) >= 10)
_add("Cartes", "📚", "card_all", "Encyclopédie", "Obtenir toutes les cartes",
     lambda g: len(g.cards) >= len(CARDS))
_add("Cartes", "🍀", "card_legend", "Coup de chance", "Obtenir une carte légendaire",
     lambda g: any(CMAP[c]["rarity"] == "legendary" for c in g.cards))
_add("Cartes", "💪", "card_max", "Pleine puissance", "Monter une carte au niveau maximum",
     lambda g: any(g.card_level(c) >= len(CMAP[c]["values"]) > 1 for c in g.cards))
_add("Cartes", "🎁", "chests_50", "Déballeur", "Ouvrir 50 coffres", lambda g: g.stats["chests_opened"] >= 50)

# Temps
for v, name in [(3600, "Pause café"), (36000, "Fidèle"), (360000, "Locataire de la barre")]:
    _add("Temps", "⏱", f"time_{v}", name, f"Jouer {v // 3600} h (jeu ouvert)",
         lambda g, v=v: g.stats["play_time"] >= v)
_add("Temps", "💤", "offline", "Bonne nuit", "Revenir après des gains hors-ligne",
     lambda g: g.stats["offline_earned"] > 0)

# Secrets
_add("Secrets", "🦉", "night_owl", "Insomniaque", "Jouer entre 3 h et 4 h du matin",
     lambda g: time.localtime().tm_hour == 3, secret=True)
_add("Secrets", "💔", "regrets", "Regrets", "Vendre un bâtiment niveau 50 ou plus",
     lambda g: g.stats["best_sold_level"] >= 50, secret=True)
_add("Secrets", "🧖", "sauna", "Sauna stellaire", "Coller 5 Forges stellaires",
     lambda g: _longest_run(g, lambda b: b == "star") >= 5, secret=True)
_add("Secrets", "🪙", "miser", "Radin", "Avoir 1M d'argent et une barre vide",
     lambda g: g.money >= 1e6 and not any(g.slots), secret=True)
_add("Secrets", "🙈", "distracted", "Distrait", "Laisser filer 10 pièces dorées",
     lambda g: g.stats["coins_missed"] >= 10, secret=True)

AMAP = {a["id"]: a for a in ACHIEVEMENTS}
assert len(AMAP) == len(ACHIEVEMENTS), "identifiants de succès en double"
