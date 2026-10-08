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

BASE_SLOTS = 5
MAX_SLOTS = 16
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
