"""Tables de contenu : tout ce qu'on ajoute au jeu commence ici."""

BUILDINGS = [
    dict(id="farm",    name="Ferme",           icon="🌾", cost=10,    inc=0.5,   color="#4f8f35"),
    dict(id="saw",     name="Scierie",         icon="🪓", cost=120,   inc=4,     color="#8d5f33"),
    dict(id="mine",    name="Mine",            icon="⛏", cost=1.5e3, inc=30,    color="#5f6070"),
    dict(id="factory", name="Usine",           icon="🏭", cost=2e4,   inc=250,   color="#a8492f"),
    dict(id="bank",    name="Banque",          icon="🏦", cost=3e5,   inc=2.2e3, color="#b08b17"),
    dict(id="lab",     name="Laboratoire",     icon="🧪", cost=5e6,   inc=2e4,   color="#2f7fa8"),
    dict(id="port",    name="Spatioport",      icon="🚀", cost=8e7,   inc=2e5,   color="#5d3fa8"),
    dict(id="portal",  name="Portail",         icon="🌀", cost=1.5e9, inc=2.5e6, color="#a8327f"),
    dict(id="star",    name="Forge stellaire", icon="☀", cost=3e10,  inc=3e7,   color="#c26a12"),
    # Débloqués par la Transcendance (clé "transcend" = nombre de transcendances requises)
    dict(id="hole",    name="Trou noir",       icon="🕳", cost=1e13,  inc=6e9,   color="#454570", transcend=1),
    dict(id="nebula",  name="Nébuleuse",       icon="✴", cost=5e15,  inc=1.8e12, color="#7d3fb0", transcend=2),
    dict(id="multi",   name="Multivers",       icon="♾", cost=3e18,  inc=6.6e14, color="#1f8a8a", transcend=3),
]
BMAP = {b["id"]: b for b in BUILDINGS}

PERKS = [
    dict(id="prod",    icon="⚡", name="Productivité", desc="+25 % de revenus",          base=1, growth=2, max=None),
    dict(id="start",   icon="💰", name="Capital",      desc="Argent de départ x10",      base=1, growth=2, max=8),
    dict(id="land",    icon="🧱", name="Terrain",      desc="+1 case dès le départ",     base=2, growth=2, max=6),
    dict(id="deal",    icon="🏷", name="Négociation",  desc="-5 % sur les bâtiments",    base=2, growth=2, max=10),
    dict(id="click",   icon="👆", name="Clic doré",    desc="Clic = +1 s de revenus",    base=1, growth=2, max=10),
    dict(id="offline", icon="💤", name="Sommeil",      desc="+15 % de gains hors-ligne", base=1, growth=2, max=5),
]
PMAP = {p["id"]: p for p in PERKS}

# --- Transcendance ----------------------------------------------------------
# Réinitialise étoiles, bonus d'étoiles et renaissances ; rapporte des reliques ◆.
# Les reliques ne se perdent jamais. L'emballement des étoiles est gardé, mais la racine
# quatrième fait le mur : il faut 16x plus d'étoiles pour 2x plus de reliques.
TRANSCEND_MIN = 1e6           # étoiles gagnées (au total) pour pouvoir transcender
RELIC_FACTOR = 3              # reliques = floor(RELIC_FACTOR * (étoiles / TRANSCEND_MIN) ** 0.25)
RELIC_BONUS = 0.5             # chaque relique gagnée : +50 % de revenus, pour toujours
STAR_BONUS = 0.10             # chaque étoile gagnée : +10 % (amélioré par l'Écho stellaire)

RELICS = [
    dict(id="cosmos",   icon="🌠", name="Puissance cosmique", desc="Revenus x2",
         base=1, growth=3, max=None),
    dict(id="echo",     icon="✨", name="Écho stellaire",     desc="Chaque étoile : +2 % de bonus en plus",
         base=1, growth=2, max=10),
    dict(id="heritage", icon="📜", name="Héritage",           desc="Garde les bonus d'étoiles (sauf Productivité)",
         base=2, growth=1, max=1),
    dict(id="horizon",  icon="🗺", name="Horizon",            desc="+1 case maximum (16 → 20)",
         base=1, growth=2, max=4),
    dict(id="warp",     icon="⏳", name="Distorsion",         desc="+4 h de gains hors-ligne max",
         base=1, growth=2, max=4),
]
RMAP = {r["id"]: r for r in RELICS}

BASE_SLOTS = 5
MAX_SLOTS = 16                # sans le bonus Horizon
MILESTONES = (10, 25, 50, 100, 150, 200, 300, 400, 500)
STAR_UNIT = 1e5           # étoiles = floor(sqrt(gains de la partie / STAR_UNIT))
OFFLINE_CAP = 8 * 3600

# --- Voisinage --------------------------------------------------------------
# Bonus pour chaque voisin direct du même type.
SAME_TYPE_BONUS = 0.25
# Effets entre types différents : (bâtiment qui reçoit, voisin) -> bonus.
# Une valeur négative est un malus. Vide pour l'instant : la phase 2 le remplira,
# par ex. ("farm", "factory"): -0.30  # la pollution de l'usine gêne la ferme
PAIR_RULES = {}
