"""Coffres de plans 🎁 et cartes 🎴 : un gacha léger, sans argent réel.

Une carte équipée change les règles du jeu (surtout le voisinage). Chaque doublon fait monter
la carte de niveau ; au niveau max, les doublons deviennent des fragments 🔹, qui servent à
fabriquer la carte de son choix.

Champs d'une carte : id, icon, name, rarity, kind, values (une valeur par niveau), desc
(gabarit où {v} est la valeur du niveau), et selon le type : target (bâtiment ou règles).
"""

RARITIES = {
    #             nom,          poids, couleur,   fragments d'un doublon, prix de fabrication
    "common":    ("Commune",    60, "#a4a9b3", 5, 20),
    "rare":      ("Rare",       30, "#4d9fff", 15, 60),
    "epic":      ("Épique",      9, "#b46cff", 50, 200),
    "legendary": ("Légendaire",  1, "#ffb340", 200, 800),
}
RARITY_ORDER = ["common", "rare", "epic", "legendary"]

LEVEL_COPIES = (1, 2, 4, 8, 16)   # exemplaires cumulés pour atteindre les niveaux 1 à 5
PITY = 20                         # un épique (ou mieux) garanti au plus tard tous les 20 coffres
CARD_SLOTS = 3                    # emplacements de base, +1 par transcendance (2 de plus au max)

CHEST_MIN_PRICE = 500
CHEST_INCOME_SECONDS = 600        # un coffre acheté coûte 10 min de revenus...
CHEST_PRICE_GROWTH = 1.6          # ...x1.6 à chaque achat dans la même partie
CHESTS_PER_TRANSCEND = 5

CARDS = [
    # --- Communes : petits bonus simples ---
    dict(id="compost", icon="🌱", name="Compost", rarity="common", kind="boost", target="farm",
         values=[0.2, 0.3, 0.4, 0.5, 0.6], desc="Fermes +{v:.0%}"),
    dict(id="saw_blade", icon="🪚", name="Lame affûtée", rarity="common", kind="boost", target="saw",
         values=[0.2, 0.3, 0.4, 0.5, 0.6], desc="Scieries +{v:.0%}"),
    dict(id="dynamite", icon="🧨", name="Dynamite", rarity="common", kind="boost", target="mine",
         values=[0.2, 0.3, 0.4, 0.5, 0.6], desc="Mines +{v:.0%}"),
    dict(id="night_shift", icon="🌙", name="Équipe de nuit", rarity="common", kind="offline",
         values=[0.10, 0.15, 0.20, 0.25, 0.30], desc="Gains hors-ligne +{v:.0%} (100 % max)"),
    dict(id="fairy_fingers", icon="🤌", name="Doigts de fée", rarity="common", kind="click",
         values=[1, 2, 3, 4, 5], desc="Clic : +{v} s de revenus"),
    dict(id="prospector", icon="🔍", name="Prospecteur", rarity="common", kind="jackpot",
         values=[0.2, 0.4, 0.6, 0.8, 1.0], desc="Jackpot de la pièce dorée +{v:.0%}"),
    # --- Rares : effacent un malus de voisinage (puis le transforment en bonus) ---
    dict(id="filter", icon="♻", name="Filtre à particules", rarity="rare", kind="rule",
         target=[("farm", "factory")], values=[0.0, 0.1, 0.2, 0.3, 0.4],
         desc="Pollution de l'Usine sur la Ferme : {v:+.0%} au lieu de −30 %"),
    dict(id="cartel", icon="🤝", name="Entente", rarity="rare", kind="rule",
         target=[("bank", "bank")], values=[0.0, 0.1, 0.2, 0.3, 0.4],
         desc="Banque à côté d'une Banque : {v:+.0%} au lieu de −20 %"),
    dict(id="radiator", icon="❄", name="Radiateur", rarity="rare", kind="rule",
         target=[("star", "star")], values=[0.0, 0.1, 0.2, 0.25, 0.3],
         desc="Forge à côté d'une Forge : {v:+.0%} au lieu de −15 %"),
    dict(id="dampers", icon="🔧", name="Amortisseurs", rarity="rare", kind="rule",
         target=[("lab", "mine")], values=[0.0, 0.1, 0.2, 0.3, 0.4],
         desc="Mine à côté d'un Laboratoire : {v:+.0%} au lieu de −25 %"),
    dict(id="magnet", icon="🧲", name="Aimant", rarity="rare", kind="magnet",
         values=[3, 4, 5, 6, 8], desc="Les pièces dorées restent +{v} s"),
    # --- Épiques : changent la forme du puzzle ---
    dict(id="bridge", icon="🌉", name="Pont", rarity="epic", kind="bridge", values=[1],
         desc="Deux bâtiments séparés par une case vide sont voisins"),
    dict(id="golden_fields", icon="🌻", name="Crédit agricole", rarity="epic", kind="rule",
         target=[("farm", "bank"), ("bank", "farm")], values=[0.3, 0.4, 0.5, 0.6, 0.7],
         desc="Ferme et Banque côte à côte : {v:+.0%} aux deux"),
    dict(id="astrologer", icon="🔭", name="Astrologue", rarity="epic", kind="stars",
         values=[0.10, 0.15, 0.20, 0.25, 0.30], desc="+{v:.0%} d'étoiles à chaque renaissance"),
    dict(id="echo_amp", icon="📡", name="Écho amplifié", rarity="epic", kind="copy",
         values=[0.10, 0.15, 0.20, 0.25, 0.30], desc="Le Portail copie +{v:.0%} de ses voisins en plus"),
    # --- Légendaires ---
    dict(id="cornerstone", icon="🏛", name="Pierre angulaire", rarity="legendary", kind="cornerstone",
         values=[0.25, 0.30, 0.35, 0.40, 0.50],
         desc="Le bâtiment le plus à gauche reçoit {v:.0%} des bonus de voisinage de tous les autres"),
    dict(id="architect", icon="📐", name="Grand architecte", rarity="legendary", kind="architect",
         values=[0.15, 0.20, 0.25, 0.30, 0.35], desc="Tout voisin du même type : {v:+.0%} en plus"),
]
CMAP = {c["id"]: c for c in CARDS}
assert len(CMAP) == len(CARDS), "identifiants de cartes en double"


def level_for(copies, card):
    """Niveau d'une carte selon le nombre d'exemplaires obtenus (0 = pas encore obtenue)."""
    lvl = sum(1 for need in LEVEL_COPIES if copies >= need)
    return min(lvl, len(card["values"]))


def describe(card, level):
    """Description de la carte au niveau donné (niveau 1 si elle n'est pas encore obtenue)."""
    v = card["values"][max(1, min(level, len(card["values"]))) - 1]
    return card["desc"].format(v=v)
