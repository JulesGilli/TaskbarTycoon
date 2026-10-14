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

# --- Évolutions -------------------------------------------------------------
# Au niveau EVOLVE_LEVEL, un bâtiment peut évoluer : il garde sa famille ("b" dans la case),
# mais prend un palier "t", une nouvelle forme (icône, nom, règles de voisinage), un revenu de base
# x TIER_INCOME, et repart au niveau 1 avec des améliorations x TIER_UPGRADE_COST plus chères.
EVOLVE_LEVEL = 50
EVOLVE_COST = 20              # coût = 20 x le prix de la prochaine amélioration
TIER_INCOME = 10
TIER_UPGRADE_COST = 2
EVOLUTIONS = {
    "farm":    [dict(id="ranch",     name="Ranch",              icon="🐄"),
                dict(id="agro",      name="Agro-empire",        icon="🚜")],
    "saw":     [dict(id="carpentry", name="Menuiserie",         icon="🪑"),
                dict(id="luthier",   name="Lutherie",           icon="🎻")],
    "mine":    [dict(id="diamond",   name="Mine de diamants",   icon="💎"),
                dict(id="drill",     name="Forage planétaire",  icon="🌋")],
    "factory": [dict(id="assembly",  name="Chaîne de montage",  icon="⚙"),
                dict(id="robot",     name="Usine robotisée",    icon="🤖")],
    "bank":    [dict(id="stock",     name="Bourse",             icon="💹"),
                dict(id="treasury",  name="Trésor royal",       icon="👑")],
    "lab":     [dict(id="institute", name="Institut",           icon="🔬"),
                dict(id="accel",     name="Accélérateur",       icon="⚛")],
    "port":    [dict(id="orbital",   name="Station orbitale",   icon="🛰"),
                dict(id="fleet",     name="Flotte stellaire",   icon="🛸")],
    "portal":  [dict(id="vortex",    name="Vortex",             icon="🌪"),
                dict(id="nexus",     name="Nexus",              icon="💫")],
    "star":    [dict(id="dyson",     name="Sphère de Dyson",    icon="🌞"),
                dict(id="galactic",  name="Forge galactique",   icon="🌟")],
}


def _forms():
    forms = {}
    for b in BUILDINGS:
        forms[b["id"]] = dict(id=b["id"], name=b["name"], icon=b["icon"], color=b["color"],
                              family=b["id"], tier=0)
        for t, e in enumerate(EVOLUTIONS.get(b["id"], []), start=1):
            r, g, bl = (int(b["color"][k:k + 2], 16) for k in (1, 3, 5))
            f = 0.85 if t == 1 else 0.7       # plus sombre à chaque palier
            color = "#%02x%02x%02x" % (int(r * f), int(g * f), int(bl * f))
            forms[e["id"]] = dict(e, color=color, family=b["id"], tier=t)
    return forms


FORMS = _forms()              # id de forme -> nom, icône, couleur, famille, palier

PERKS = [
    dict(id="prod",    icon="⚡", name="Productivité", desc="+25 % de revenus",          base=1, growth=2, max=None),
    dict(id="start",   icon="💰", name="Capital",      desc="Argent de départ x10",      base=1, growth=2, max=8),
    dict(id="land",    icon="🧱", name="Terrain",      desc="+1 case dès le départ",     base=2, growth=2, max=6),
    dict(id="deal",    icon="🏷", name="Négociation",  desc="-5 % sur les bâtiments",    base=2, growth=2, max=10),
    dict(id="click",   icon="👆", name="Clic doré",    desc="Clic = +1 s de revenus",    base=1, growth=2, max=10),
    dict(id="offline", icon="💤", name="Sommeil",      desc="+15 % de gains hors-ligne", base=1, growth=2, max=5),
    dict(id="luck",    icon="🍀", name="Chance",       desc="Pièces dorées 10 % plus fréquentes", base=2, growth=2, max=10),
    # Automatisation (réglages : clic droit sur la poignée ⋮)
    dict(id="foreman",    icon="👷", name="Contremaître",
         desc="Améliore le moins cher toutes les 5 s (+1 par niveau)", base=20, growth=3, max=5),
    dict(id="architect",  icon="📋", name="Architecte",
         desc="Reconstruit ta disposition après une renaissance", base=50, growth=1, max=1),
    dict(id="accountant", icon="🧮", name="Comptable",
         desc="Renaît tout seul au seuil d'étoiles choisi", base=100, growth=1, max=1),
]

# --- Automatisation ---------------------------------------------------------
FOREMAN_INTERVAL = 5.0
ACCOUNTANT_RATIOS = (1.0, 2.0, 5.0)   # renaître quand le gain = x fois les étoiles déjà gagnées
ACCOUNTANT_MIN_GAIN = 10              # jamais pour moins de 10 étoiles
PMAP = {p["id"]: p for p in PERKS}

# --- Pièce dorée ------------------------------------------------------------
# Apparaît de temps en temps sur une case occupée, seulement quand la barre est visible.
COIN_INTERVAL = (180, 480)    # secondes entre deux pièces (divisé par 1 + 10 % par niveau de Chance)
COIN_LIFETIME = 12            # secondes pour la ramasser
FRENZY_MULT = 7               # Frénésie : revenus x7...
FRENZY_TIME = 30              # ...pendant 30 s
JACKPOT_TIME = 15 * 60        # Jackpot : 15 min de revenus d'un coup
HELPER_LEVELS = 5             # Coup de main : niveaux gratuits pour le bâtiment sous la pièce
SHOOTING_STAR = 0.10          # Étoile filante : 10 % des étoiles en attente (au moins 1)
COIN_EFFECTS = [              # (effet, poids du tirage)
    ("frenzy", 38),
    ("jackpot", 32),
    ("helper", 18),
    ("chest", 8),             # un coffre de plans
    ("shooting_star", 4),
]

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
    dict(id="atlas",    icon="🧭", name="Cartographe",        desc="+1 choix de biome à la renaissance",
         base=2, growth=2, max=2),
]
RMAP = {r["id"]: r for r in RELICS}

# --- Biomes -----------------------------------------------------------------
# À chaque renaissance, on choisit le biome de la partie suivante parmi BIOME_CHOICES tirés au
# hasard (+ la Plaine, toujours proposée). Effets possibles :
#   boost {famille: x}  ("_base" = familles non cosmiques sans valeur propre)
#   income x · adjacency x (effets de voisinage) · cost x (constructions et améliorations)
#   slots_cap n · offline False · milestone_shift n (paliers x2 atteints n niveaux plus tôt)
#   coin_rate x · jackpot x · stars x · rules {(reçoit, voisin): (bonus, nom)}
#   transcend n : n'apparaît qu'après n transcendances
BIOME_CHOICES = 3
BIOMES = [
    dict(id="plains", icon="🌿", name="Plaine tempérée", color=None, desc=["Aucun effet"]),
    dict(id="desert", icon="🏜", name="Désert", color="#c9a227",
         desc=["Mines x2", "Fermes et Scieries −50 %"],
         boost={"mine": 2.0, "farm": 0.5, "saw": 0.5}),
    dict(id="archipelago", icon="🏝", name="Archipel", color="#2f9fb5",
         desc=["Effets de voisinage x2", "10 cases maximum"], adjacency=2.0, slots_cap=10),
    dict(id="metropolis", icon="🏙", name="Métropole", color="#8a8aa0",
         desc=["Constructions et améliorations −30 %", "Aucun gain hors-ligne"], cost=0.7, offline=False),
    dict(id="forest", icon="🌲", name="Forêt ancienne", color="#3f7f3a",
         desc=["Scieries x3", "Paliers x2 atteints 5 niveaux plus tôt", "Usines −30 %"],
         boost={"saw": 3.0, "factory": 0.7}, milestone_shift=5),
    dict(id="volcano", icon="🌋", name="Volcan", color="#c0392b",
         desc=["Mines, Usines et Forges x1.5", "Pollution sur les Fermes : −60 %"],
         boost={"mine": 1.5, "factory": 1.5, "star": 1.5}, rules={("farm", "factory"): (-0.60, "Cendres")}),
    dict(id="gold_coast", icon="🏖", name="Côte d'or", color="#e0b030",
         desc=["Pièces dorées 2x plus fréquentes", "Jackpots +50 %", "Revenus −10 %"],
         coin_rate=2.0, jackpot=1.5, income=0.9),
    dict(id="tundra", icon="❄", name="Toundra", color="#9fc5e8",
         desc=["+50 % d'étoiles à la renaissance", "Revenus −25 %"], stars=1.5, income=0.75),
    dict(id="rift", icon="🌌", name="Faille cosmique", color="#7b4fd6", transcend=1,
         desc=["Bâtiments cosmiques x3", "Autres bâtiments −20 %"],
         boost={"hole": 3.0, "nebula": 3.0, "multi": 3.0, "_base": 0.8}),
]
BIOME_MAP = {b["id"]: b for b in BIOMES}

BASE_SLOTS = 5
MAX_SLOTS = 16                # sans le bonus Horizon
MILESTONES = (10, 25, 50, 100, 150, 200, 300, 400, 500)
STAR_UNIT = 1e5           # étoiles = floor(sqrt(gains de la partie / STAR_UNIT))
OFFLINE_CAP = 8 * 3600

# --- Voisinage --------------------------------------------------------------
# Chaque bâtiment a un partenaire (bonus) et souvent un rival (malus) : poser 16 fois
# le même bâtiment ne doit pas être la meilleure stratégie.

# Voisin direct du même type : +25 % par défaut, sauf exceptions (bonus, nom).
SAME_TYPE_BONUS = 0.25
SAME_TYPE = {
    "bank":   (-0.20, "Concurrence"),
    "star":   (-0.15, "Surchauffe"),
    "nebula": (0.50, "Amas"),
    "multi":  (-0.50, "Paradoxe"),
    # formes évoluées (le bâtiment qui reçoit décide)
    "assembly": (0.50, "Production en série"),
    "stock":    (0.30, "Place financière"),
    "dyson":    (0.10, "Essaim"),
    "galactic": (0.25, "Constellation"),
}

# Types différents : (bâtiment qui reçoit, voisin) -> (bonus, nom). Un bonus négatif est un malus.
# "*" = n'importe quel autre type. Les règles qui correspondent s'additionnent.
PAIR_RULES = {
    ("farm", "saw"):      (0.40, "Village"),
    ("saw", "farm"):      (0.40, "Village"),
    ("farm", "factory"):  (-0.30, "Pollution"),
    ("mine", "saw"):      (0.30, "Étais"),
    ("factory", "mine"):  (0.75, "Industrie"),
    ("bank", "factory"):  (0.50, "Investissement"),
    ("lab", "bank"):      (0.40, "Mécénat"),
    ("lab", "mine"):      (-0.25, "Vibrations"),
    ("port", "factory"):  (0.50, "Logistique"),
    ("port", "lab"):      (0.40, "Recherche spatiale"),
    ("star", "port"):     (1.00, "Ravitaillement"),   # alterner Forge/Spatioport bat la monoculture
    ("star", "portal"):   (0.40, "Flux"),
    ("hole", "star"):     (0.80, "Accrétion"),
    ("*", "hole"):        (-0.40, "Gravité"),
    ("nebula", "star"):   (0.50, "Pouponnière"),
    ("multi", "*"):       (0.30, "Convergence"),

    # --- Formes évoluées ---
    # Une règle sur une forme passe avant celle de sa famille : ("ranch", "factory") remplace
    # ("farm", "factory"). Sans règle propre, une forme hérite de celles de sa famille.
    ("ranch", "factory"):   (0.10, "Fourrage"),          # ne craint plus l'Usine...
    ("bank", "ranch"):      (-0.20, "Odeurs"),           # ...mais gêne la Banque
    ("agro", "factory"):    (0.40, "Agro-industrie"),
    ("agro", "bank"):       (0.30, "Subventions"),
    ("saw", "agro"):        (-0.20, "Déforestation"),
    ("bank", "carpentry"):  (0.20, "Mobilier de luxe"),
    ("luthier", "lab"):     (0.40, "Acoustique"),
    ("luthier", "factory"): (-0.30, "Bruit"),
    ("bank", "diamond"):    (0.50, "Joyaux"),
    ("drill", "factory"):   (0.60, "Extraction lourde"),
    ("*", "drill"):         (-0.15, "Séismes"),
    ("farm", "robot"):      (0.0, "Usine propre"),       # plus de pollution
    ("robot", "lab"):       (0.50, "Automatisation"),
    ("*", "treasury"):      (0.10, "Mécénat royal"),
    ("institute", "mine"):  (0.0, "Isolation"),          # plus de vibrations
    ("institute", "port"):  (0.40, "Programme spatial"),
    ("*", "accel"):         (-0.10, "Radiations"),
    ("orbital", "star"):    (0.50, "Orbite solaire"),
    ("fleet", "*"):         (0.20, "Escorte"),
    ("*", "nexus"):         (-0.10, "Instabilité"),
    ("galactic", "hole"):   (0.50, "Disque d'accrétion"),
}

# Bonus à toute la barre, par exemplaire posé : forme ou famille -> (bonus, nom).
AURAS = {"lab": (0.05, "Recherche"), "accel": (0.10, "Recherche avancée")}

# Copie une part des revenus de base des voisins (hors autres copieurs) : forme ou famille -> (part, nom).
COPY_RULES = {"portal": (0.20, "Écho"), "vortex": (0.30, "Écho"), "nexus": (0.40, "Écho")}
