"""Logique du jeu, sans aucune dépendance à l'interface."""
import json
import math
import random
import time
from collections import defaultdict

from .achievements import ACH_BONUS, ACHIEVEMENTS, AMAP
from .cards import (CARD_SLOTS, CARDS, CHEST_INCOME_SECONDS, CHEST_MIN_PRICE, CHEST_PRICE_GROWTH,
                    CHESTS_PER_TRANSCEND, CMAP, PITY, RARITIES, RARITY_ORDER, level_for)
from .challenges import CHMAP
from .unlocks import FEATURES, PERK_UNLOCK
from .content import (ACCOUNTANT_MIN_GAIN, ACCOUNTANT_RATIOS, AURAS, BASE_SLOTS, BIOMES,
                      BIOME_CHOICES, BIOME_MAP, BMAP, COIN_EFFECTS, COIN_INTERVAL, COIN_LIFETIME,
                      COPY_RULES, EVOLUTIONS, EVOLVE_COST, EVOLVE_LEVEL, FOREMAN_INTERVAL, FORMS,
                      FRENZY_MULT, FRENZY_TIME, HELPER_LEVELS, JACKPOT_TIME, MAX_SLOTS, MILESTONES,
                      OFFLINE_CAP, PAIR_RULES, PMAP, RELIC_BONUS, RELIC_FACTOR, RMAP, SAME_TYPE,
                      SAME_TYPE_BONUS, SHOOTING_STAR, STAR_BONUS, STAR_UNIT, TIER_INCOME,
                      TIER_UPGRADE_COST, TRANSCEND_MIN)

STAT_DEFAULTS = dict(
    play_time=0.0,          # secondes passées avec le jeu ouvert
    run_time=0.0,           # durée de la partie en cours (hors-ligne compris)
    buildings_built=0,
    upgrades=0,
    buildings_sold=0,
    slots_bought=0,
    clicks=0,
    click_earned=0.0,
    perks_bought=0,
    offline_earned=0.0,
    best_income=0.0,        # meilleur revenu/s jamais atteint
    best_run_earned=0.0,    # plus gros gains sur une partie terminée
    fastest_rebirth=None,   # partie la plus courte avant une renaissance (s)
    max_level=0,            # plus haut niveau atteint par un bâtiment
    rebirths_total=0,       # renaissances de toutes les transcendances
    best_sold_level=0,      # plus haut niveau d'un bâtiment vendu
    coins_clicked=0,        # pièces dorées ramassées
    coins_missed=0,         # pièces dorées laissées filer
    frenzies=0,
    coin_earned=0.0,        # argent gagné par les Jackpots
    chests_opened=0,
    chests_bought=0,
    cards_crafted=0,
    evolutions=0,
    auto_upgrades=0,        # améliorations faites par le Contremaître
    auto_builds=0,          # bâtiments posés par l'Architecte
    auto_rebirths=0,        # renaissances lancées par le Comptable
    challenges_failed=0,
)

AUTO_DEFAULTS = {"foreman": True, "architect": True, "accountant": True,
                 "ratio": ACCOUNTANT_RATIOS[0], "biome": "plains"}

# Événements émis (les écouteurs reçoivent le jeu puis les arguments nommés) :
#   build(i, bid)  upgrade(i, levels)  sell(i, bid, value)  swap(i, j)  slot(count)
#   click(value)   rebirth(gain)       perk(pid, level)     offline(gain, seconds)
#   transcend(gain, stars)              relic(rid, level)   achievement(aid)
#   coin_spawn(i)  coin(i, effect, value)  coin_missed(i)
#   chests(count, source)  card(cid, level, new, fragments)  equip(cid, on)
#   evolve(i, form, tier)  biome(bid)  auto_rebirth(gain, biome)
#   challenge_start(cid)  challenge_done(cid)  challenge_failed(cid, reason)  unlock(fid)


class Game:
    # Progression : les fonctionnalités se débloquent petit à petit (False = tout est ouvert,
    # utile pour les tests et les simulateurs).
    PROGRESSIVE = True

    def __init__(self):
        self._listeners = defaultdict(list)
        self.rng = random.Random()
        self._reset_state()
        self._register_stats()
        self._register_achievements()
        self._register_chests()
        self.on("build", lambda g, i, **d: self.layout_pending.discard(i))

    def _reset_state(self):
        self.money = 10.0
        self.run_earned = 0.0
        self.total_earned = 0.0
        self.stars = 0
        self.stars_total = 0
        self.rebirths = 0
        self.perks = {}
        self.slots = [None] * BASE_SLOTS
        self.relics = 0             # reliques à dépenser
        self.relics_total = 0       # reliques gagnées depuis toujours (donnent le bonus)
        self.relic_perks = {}
        self.transcendences = 0
        self.achievements = {}      # id -> date de déblocage (timestamp)
        self._ach_clock = 0.0
        self.cards = {}             # id -> exemplaires obtenus
        self.equipped = []          # cartes actives (gardées après renaissance et transcendance)
        self.chests = 0             # coffres pas encore ouverts
        self.fragments = 0          # 🔹 pour fabriquer des cartes
        self.pity = 0               # coffres ouverts depuis le dernier épique ou mieux
        self.chests_bought_run = 0  # achats de coffres dans la partie en cours (fait monter le prix)
        self.forms_seen = []        # formes évoluées déjà obtenues (affichées dans le guide)
        self.biome = "plains"       # biome de la partie en cours
        self.biome_offers = []      # biomes proposés à la prochaine renaissance (tirés une fois par partie)
        self.biomes_seen = []
        self.auto = dict(AUTO_DEFAULTS)     # réglages de l'automatisation
        self.layout = []            # disposition mémorisée à la dernière renaissance (familles ou None)
        self.layout_pending = set() # cases que l'Architecte doit encore reconstruire
        self.challenge = None       # défi en cours : {"id": ..., "time": secondes}
        self.challenges_done = {}   # id -> date de réussite
        self.unlocked = {}          # fonctionnalité -> date de déblocage
        self.hints_done = []        # bulles du tutoriel déjà vues
        self._auto_clock = {"foreman": 0.0, "architect": 0.0, "accountant": 0.0}
        self.stats = dict(STAT_DEFAULTS)
        # Pièce dorée et effets temporaires : ne sont pas sauvegardés
        self.coin = None            # {"slot": i, "left": secondes restantes}
        self.coin_timer = self.next_coin_delay()
        self.buffs = {}             # effet -> secondes restantes

    def wipe(self):
        """Efface toute la progression mais garde les écouteurs branchés."""
        self._reset_state()

    def clone(self):
        """Copie indépendante de l'état, sans les écouteurs externes (pour simuler un coup)."""
        g = Game()
        g.from_dict(json.loads(json.dumps(self.to_dict())))
        return g

    def __deepcopy__(self, memo):
        # Un deepcopy naïf garderait des écouteurs qui modifient le jeu d'origine.
        return self.clone()

    # ----- événements -----
    def on(self, event, fn):
        self._listeners[event].append(fn)
        return fn

    def emit(self, event, **data):
        for fn in list(self._listeners[event]):
            fn(self, **data)

    def _inc(self, key, n=1):
        self.stats[key] = (self.stats.get(key) or 0) + n

    def _register_stats(self):
        def on_upgrade(g, i, levels):
            self._inc("upgrades", levels)
            self.stats["max_level"] = max(self.stats["max_level"], self.slots[i]["lvl"])

        def on_click(g, value):
            self._inc("clicks")
            self._inc("click_earned", value)

        self.on("build", lambda g, **d: self._inc("buildings_built"))
        self.on("upgrade", on_upgrade)
        def on_sell(g, lvl, **d):
            self._inc("buildings_sold")
            self.stats["best_sold_level"] = max(self.stats["best_sold_level"], lvl)

        self.on("sell", on_sell)
        self.on("slot", lambda g, **d: self._inc("slots_bought"))
        self.on("click", on_click)
        self.on("perk", lambda g, **d: self._inc("perks_bought"))
        self.on("offline", lambda g, gain, seconds: self._inc("offline_earned", gain))
        self.on("rebirth", lambda g, **d: self._inc("rebirths_total"))

    # ----- succès -----
    ACH_EVENTS = ("build", "upgrade", "sell", "swap", "slot", "click", "rebirth", "perk",
                  "offline", "transcend", "relic", "coin", "coin_missed", "card", "equip", "evolve",
                  "biome", "auto_rebirth", "challenge_done")

    def _register_achievements(self):
        # enregistrés après les statistiques : elles sont déjà à jour quand on vérifie
        for ev in self.ACH_EVENTS:
            self.on(ev, lambda g, **d: self.check_achievements())

    def check_achievements(self):
        """Débloque les succès remplis ; renvoie la liste des identifiants nouvellement obtenus."""
        new = []
        for a in ACHIEVEMENTS:
            if a["id"] in self.achievements:
                continue
            try:
                ok = a["cond"](self)
            except Exception:
                ok = False
            if ok:
                self.achievements[a["id"]] = time.time()
                new.append(a["id"])
        for aid in new:
            self.emit("achievement", aid=aid)
        self.check_unlocks()
        return new

    # ----- progression -----
    def feature(self, fid):
        """La fonctionnalité est-elle disponible (débloquée, ou progression désactivée) ?"""
        return not self.PROGRESSIVE or fid in self.unlocked

    def perk_available(self, pid):
        return pid not in PERK_UNLOCK or self.feature(PERK_UNLOCK[pid])

    def check_unlocks(self):
        """Débloque les fonctionnalités dont la condition est remplie ; renvoie les nouvelles."""
        if not self.PROGRESSIVE:
            return []
        new = []
        for f in FEATURES:
            if f["id"] in self.unlocked:
                continue
            try:
                ok = f["cond"](self)
            except Exception:
                ok = False
            if ok:
                self.unlocked[f["id"]] = time.time()
                new.append(f["id"])
        for fid in new:
            self.emit("unlock", fid=fid)
        return new

    def achievement_mult(self):
        return 1 if self.challenge else 1 + ACH_BONUS * len(self.achievements)

    # ----- cartes : effets -----
    def card_level(self, cid):
        return level_for(self.cards.get(cid, 0), CMAP[cid])

    def card_value(self, kind, target=None):
        """Somme des effets des cartes équipées de ce type (et de cette cible)."""
        if self.challenge:          # cartes suspendues pendant un défi
            return 0.0
        total = 0.0
        for cid in self.equipped:
            c = CMAP[cid]
            if c["kind"] == kind and (target is None or c.get("target") == target):
                total += c["values"][self.card_level(cid) - 1]
        return total

    def _card_rule(self, key):
        """(valeur, nom de la carte) si une carte équipée remplace cette règle de voisinage."""
        if self.challenge:
            return None
        for cid in self.equipped:
            c = CMAP[cid]
            if c["kind"] == "rule" and key in c["target"]:
                return c["values"][self.card_level(cid) - 1], c["name"]
        return None

    def card_slots(self):
        return CARD_SLOTS + min(2, self.transcendences)

    def coin_lifetime(self):
        return COIN_LIFETIME + self.card_value("magnet")

    # ----- calculs -----
    def perk(self, pid):
        """Niveau effectif d'un bonus d'étoiles (0 pendant un défi). Le niveau acheté : self.perks."""
        return 0 if self.challenge else self.perks.get(pid, 0)

    def discount(self):
        return 1 - 0.05 * self.perk("deal")

    def relic(self, rid):
        """Niveau effectif d'un bonus de relique (0 pendant un défi)."""
        return 0 if self.challenge else self.relic_perks.get(rid, 0)

    # ----- défis -----
    def in_challenge(self, cid):
        return bool(self.challenge) and self.challenge["id"] == cid

    def challenge_reward(self, cid):
        """Récompense acquise et active (les récompenses sont suspendues pendant un défi)."""
        return cid in self.challenges_done and not self.challenge

    def start_slots(self):
        return BASE_SLOTS + self.perk("land") + (1 if self.challenge_reward("minimalist") else 0)

    def start_challenge(self, cid):
        """Relance la partie (comme une renaissance si des étoiles sont prêtes) avec les contraintes du défi."""
        if self.challenge or cid not in CHMAP or not self.feature("challenges"):
            return False
        if self.stars_gain() >= 1:
            self.rebirth("plains")
        else:
            self.stats["run_time"] = 0.0
            self._enter_biome("plains")
            self.run_earned = 0.0
            self.chests_bought_run = 0
        self.challenge = {"id": cid, "time": 0.0}
        self.money = self.start_money()
        self.slots = [None] * min(self.max_slots(), self.start_slots())
        self.layout_pending = set()
        self.buffs.clear()
        self.coin = None
        self.emit("challenge_start", cid=cid)
        return True

    def _end_challenge(self, success, reason=""):
        cid = self.challenge["id"]
        self.challenge = None
        if success:
            self.challenges_done.setdefault(cid, time.time())
            self.emit("challenge_done", cid=cid)
        else:
            self._inc("challenges_failed")
            self.emit("challenge_failed", cid=cid, reason=reason)

    def abandon_challenge(self):
        if self.challenge:
            self._end_challenge(False, "abandon")

    def check_challenge(self):
        if not self.challenge:
            return
        c = CHMAP[self.challenge["id"]]
        if c.get("time_limit") and self.challenge["time"] > c["time_limit"]:
            self._end_challenge(False, "temps écoulé")
        elif c["goal"](self):
            self._end_challenge(True)

    def star_bonus(self):
        """Bonus de revenus apporté par chaque étoile gagnée."""
        return STAR_BONUS + 0.02 * self.relic("echo")

    # ----- biomes -----
    def biome_data(self):
        return BIOME_MAP.get(self.biome, BIOME_MAP["plains"])

    def biome_effect(self, key, default=1.0):
        return self.biome_data().get(key, default)

    def biome_boost(self, fam):
        boost = self.biome_data().get("boost", {})
        if fam in boost:
            return boost[fam]
        return 1.0 if BMAP[fam].get("transcend") else boost.get("_base", 1.0)

    def available_biomes(self):
        return [b["id"] for b in BIOMES if b["id"] != "plains" and b.get("transcend", 0) <= self.transcendences]

    def roll_biome_offers(self):
        pool = self.available_biomes()
        k = min(len(pool), BIOME_CHOICES + self.relic("atlas"))
        self.biome_offers = self.rng.sample(pool, k)
        return self.biome_offers

    def ensure_biome_offers(self):
        """Tirage une seule fois par partie : rouvrir le panneau ne relance pas les dés."""
        if not self.biome_offers:
            self.roll_biome_offers()
        return self.biome_offers

    def _enter_biome(self, bid):
        self.biome = bid if bid in BIOME_MAP else "plains"
        if self.biome != "plains" and self.biome not in self.biomes_seen:
            self.biomes_seen.append(self.biome)
        self.biome_offers = []
        self.emit("biome", bid=self.biome)

    def mult(self):
        if self.challenge:          # comme au premier jour
            m = 0.1 if self.in_challenge("poverty") else 1.0
            return m * self.buff_mult() * self.biome_effect("income")
        return ((1 + self.star_bonus() * self.stars_total) * (1 + 0.25 * self.perk("prod"))
                * (1.25 if self.challenge_reward("poverty") else 1)
                * (1 + RELIC_BONUS * self.relics_total) * 2 ** self.relic("cosmos")
                * self.achievement_mult() * self.buff_mult() * self.biome_effect("income"))

    def max_slots(self):
        cap = 5 if self.in_challenge("minimalist") else 10 ** 9
        return min(MAX_SLOTS + self.relic("horizon"), self.biome_effect("slots_cap", 10 ** 9), cap)

    def offline_cap(self):
        return OFFLINE_CAP + 4 * 3600 * self.relic("warp") + (2 * 3600 if self.challenge_reward("zen") else 0)

    def building_unlocked(self, bid):
        return BMAP[bid].get("transcend", 0) <= self.transcendences

    def count(self, bid):
        return sum(1 for s in self.slots if s and s["b"] == bid)

    def build_cost(self, bid):
        return (BMAP[bid]["cost"] * 1.15 ** self.count(bid) * self.discount() * self.biome_effect("cost")
                * (0.9 if self.challenge_reward("builder") else 1))

    def upgrade_cost(self, s, lvl=None):
        lvl = s["lvl"] if lvl is None else lvl
        return (BMAP[s["b"]]["cost"] * 0.6 * 1.2 ** lvl * self.discount()
                * TIER_UPGRADE_COST ** s.get("t", 0) * self.biome_effect("cost"))

    # ----- évolutions -----
    @staticmethod
    def form_id(s):
        """Forme actuelle d'une case : la famille au palier 0, sinon la forme évoluée."""
        t = s.get("t", 0)
        return EVOLUTIONS[s["b"]][t - 1]["id"] if t else s["b"]

    def form(self, s):
        return FORMS[self.form_id(s)]

    @staticmethod
    def next_form(s):
        evo = EVOLUTIONS.get(s["b"], [])
        t = s.get("t", 0)
        return FORMS[evo[t]["id"]] if t < len(evo) else None

    def can_evolve(self, i):
        s = self.slots[i]
        return bool(s) and self.next_form(s) is not None and s["lvl"] >= EVOLVE_LEVEL

    def evolve_cost(self, i):
        return self.upgrade_cost(self.slots[i]) * EVOLVE_COST

    def evolve(self, i):
        """Fait évoluer la case i : nouvelle forme, revenu de base x10, retour au niveau 1."""
        if not self.can_evolve(i):
            return False
        cost = self.evolve_cost(i)
        if self.money < cost:
            return False
        s = self.slots[i]
        self.money -= cost
        s["spent"] += cost
        s["t"] = s.get("t", 0) + 1
        s["lvl"] = 1
        fid = self.form_id(s)
        if fid not in self.forms_seen:
            self.forms_seen.append(fid)
        self._inc("evolutions")
        self.emit("evolve", i=i, form=fid, tier=s["t"])
        return True

    # ----- voisinage -----
    @staticmethod
    def _chain(fid):
        """Forme puis famille : une règle propre à la forme passe avant celle de la famille."""
        fam = FORMS[fid]["family"]
        return (fid, fam) if fam != fid else (fid,)

    def _lookup(self, keys):
        """Première règle (carte d'abord) trouvée parmi les clés : (bonus, nom) ou None."""
        for key in keys:
            card = self._card_rule(key)
            if card:
                return card
            rule = self.biome_data().get("rules", {}).get(key) or PAIR_RULES.get(key)
            if rule:
                if key == ("farm", "factory") and rule is PAIR_RULES[key] and self.challenge_reward("polluter"):
                    return rule[0] / 2, rule[1]
                return rule
        return None

    def neighbor_effects(self, a, b):
        """Effets qu'un voisin de forme b a sur un bâtiment de forme a : liste de (nom, bonus).
        Les familles marchent aussi (une famille est la forme de palier 0)."""
        fa, fb = FORMS[a]["family"], FORMS[b]["family"]
        if fa == fb:
            pct, name = SAME_TYPE.get(a, SAME_TYPE.get(fa, (SAME_TYPE_BONUS, "Synergie")))
            card = self._card_rule((fa, fa))
            if card:
                pct, name = card
            if self.challenge_reward("monoculture"):
                pct += 0.10
            out = [(name, pct)] if pct else []
            extra = self.card_value("architect")
            if extra:
                out.append(("Grand architecte", extra))
        else:
            ca, cb = self._chain(a), self._chain(b)
            found = [self._lookup([(x, y) for x in ca for y in cb]),
                     self._lookup([(x, "*") for x in ca]),
                     self._lookup([("*", y) for y in cb])]
            out = [(r[1], r[0]) for r in found if r and r[0]]
        scale = self.biome_effect("adjacency")      # Archipel : tous les effets x2
        if self.in_challenge("hermit"):
            return []
        if self.challenge_reward("hermit"):
            scale *= 1.1
        return [(n, p * scale) for n, p in out] if scale != 1 else out

    def wildcard(self, fid, receiving=True):
        """Bonus « n'importe quel voisin » reçu (receiving) ou infligé par cette forme."""
        keys = [(x, "*") for x in self._chain(fid)] if receiving else [("*", x) for x in self._chain(fid)]
        r = self._lookup(keys)
        return r[0] if r else 0.0

    def _neighbors(self, i):
        """Voisins occupés de la case i (le Pont saute une case vide)."""
        n = len(self.slots)
        bridge = self.card_value("bridge") > 0
        out = []
        for d in (-1, 1):
            j = i + d
            if not 0 <= j < n:
                continue
            if self.slots[j]:
                out.append(j)
            elif bridge and 0 <= j + d < n and self.slots[j + d]:
                out.append(j + d)
        return out

    def adjacency(self, i):
        """Effets de voisinage sur la case i : liste de (nom, bonus), bonus négatif = malus."""
        fid = self.form_id(self.slots[i])
        out = []
        for j in self._neighbors(i):
            out += self.neighbor_effects(fid, self.form_id(self.slots[j]))
        return out

    def adjacency_mult(self, i):
        return max(0.0, 1 + sum(p for _, p in self.adjacency(i)) + self.cornerstone_bonus(i))

    def cornerstone_bonus(self, i):
        """Pierre angulaire : le bâtiment le plus à gauche reçoit une part des bonus des autres."""
        part = self.card_value("cornerstone")
        if not part:
            return 0.0
        built = [j for j, s in enumerate(self.slots) if s]
        if not built or built[0] != i:
            return 0.0
        return part * sum(max(0.0, sum(p for _, p in self.adjacency(j))) for j in built[1:])

    def link(self, i, j):
        """(effet de j sur i, effet de i sur j) pour deux cases voisines occupées, sinon None."""
        a, b = self.slots[i], self.slots[j]
        if not a or not b:
            return None
        fa, fb = self.form_id(a), self.form_id(b)
        return (sum(p for _, p in self.neighbor_effects(fa, fb)),
                sum(p for _, p in self.neighbor_effects(fb, fa)))

    def _rule_of(self, table, s):
        """Règle d'une table (AURAS, COPY_RULES) pour la forme, sinon pour la famille."""
        return table.get(self.form_id(s)) or table.get(s["b"])

    def aura(self, s):
        r = self._rule_of(AURAS, s)
        return r[0] if r else 0.0

    def copy_part(self, s):
        r = self._rule_of(COPY_RULES, s)
        if not r or self.in_challenge("hermit"):
            return 0.0
        return r[0] + self.card_value("copy")

    def aura_mult(self):
        """Bonus appliqué à toute la barre (Laboratoires...)."""
        return 1 + sum(self.aura(s) for s in self.slots if s)

    def milestones(self):
        shift = self.biome_effect("milestone_shift", 0)
        return [m - shift for m in MILESTONES]

    def milestone_mult(self, lvl):
        return 2 ** sum(1 for m in self.milestones() if lvl >= m)

    def next_milestone(self, lvl):
        return next((m for m in self.milestones() if m > lvl), None)

    def _base_income(self, i):
        """Revenu d'une case avec son voisinage, avant aura, copie et multiplicateurs globaux."""
        s = self.slots[i]
        return (BMAP[s["b"]]["inc"] * TIER_INCOME ** s.get("t", 0) * s["lvl"] * self.milestone_mult(s["lvl"])
                * self.adjacency_mult(i) * (1 + self.card_value("boost", s["b"])) * self.biome_boost(s["b"]))

    def copied_income(self, i):
        """Part de revenu copiée sur les voisins (Portail), avant multiplicateurs globaux."""
        part = self.copy_part(self.slots[i])
        if not part:
            return 0.0
        return part * sum(self._base_income(j) for j in self._neighbors(i)
                          if not self._rule_of(COPY_RULES, self.slots[j]))

    def slot_income(self, i):
        if not self.slots[i]:
            return 0.0
        return (self._base_income(i) + self.copied_income(i)) * self.aura_mult() * self.mult()

    def income(self):
        return sum(self.slot_income(i) for i in range(len(self.slots)))

    def income_if(self, i, slot):
        """Revenu total si la case i contenait `slot` (None = vide). Ne modifie rien."""
        old = self.slots[i]
        self.slots[i] = slot
        try:
            return self.income()
        finally:
            self.slots[i] = old

    def placement_preview(self, i, bid):
        """Ce que rapporterait un nouveau bâtiment bid posé sur la case vide i."""
        before = self.income()
        slot = {"b": bid, "lvl": 1, "spent": 0.0}
        old = self.slots[i]
        self.slots[i] = slot
        try:
            after = self.income()
            own = self.slot_income(i)
            own_pct = self.adjacency_mult(i) - 1
        finally:
            self.slots[i] = old
        return dict(delta=after - before, own_pct=own_pct, neighbors_delta=after - before - own)

    def click_value(self):
        return 1 + self.income() * (0.25 + 1.0 * self.perk("click") + self.card_value("click"))

    def slot_cost(self):
        k = len(self.slots) - BASE_SLOTS - self.perk("land")
        return 100 * 6 ** max(0, k)

    def start_money(self):
        return 10.0 * 10 ** self.perk("start")

    def star_gain_mult(self):
        return (1 + self.card_value("stars")) * self.biome_effect("stars")

    def stars_gain(self):
        return int(math.sqrt(max(0.0, self.run_earned) / STAR_UNIT) * self.star_gain_mult() + 1e-9)

    def next_star_at(self):
        return STAR_UNIT * ((self.stars_gain() + 1) / self.star_gain_mult()) ** 2

    def perk_cost(self, pid):
        p = PMAP[pid]
        return p["base"] * p["growth"] ** self.perks.get(pid, 0)

    def perk_maxed(self, pid):
        m = PMAP[pid]["max"]
        return m is not None and self.perks.get(pid, 0) >= m

    def relic_cost(self, rid):
        r = RMAP[rid]
        return r["base"] * r["growth"] ** self.relic_perks.get(rid, 0)

    def relic_maxed(self, rid):
        m = RMAP[rid]["max"]
        return m is not None and self.relic_perks.get(rid, 0) >= m

    def transcend_stars(self):
        """Étoiles prises en compte : celles déjà gagnées + celles de la partie en cours."""
        return self.stars_total + self.stars_gain()

    def relics_gain(self):
        stars = self.transcend_stars()
        if stars < TRANSCEND_MIN:
            return 0
        return int(RELIC_FACTOR * (stars / TRANSCEND_MIN) ** 0.25 + 1e-9)

    def next_relic_at(self):
        """Étoiles totales nécessaires pour une relique de plus."""
        return max(TRANSCEND_MIN, TRANSCEND_MIN * ((self.relics_gain() + 1) / RELIC_FACTOR) ** 4)

    # ----- temps -----
    def earn(self, amount):
        self.money += amount
        self.run_earned += amount
        self.total_earned += amount

    def advance(self, dt):
        """Fait avancer le jeu de dt secondes pendant que le jeu est ouvert."""
        inc = self.income()
        self.earn(inc * dt)
        for k in list(self.buffs):
            self.buffs[k] -= dt
            if self.buffs[k] <= 0:
                del self.buffs[k]
        self.stats["play_time"] += dt
        self.stats["run_time"] += dt
        if inc > self.stats["best_income"]:
            self.stats["best_income"] = inc
        if self.challenge:
            self.challenge["time"] += dt
            self.check_challenge()
        self._ach_clock += dt
        if self._ach_clock >= 1.0:
            self._ach_clock = 0.0
            self.check_achievements()
        self._auto_tick(dt)

    def offline(self, elapsed):
        self.buffs.clear()          # une Frénésie ne dure pas pendant l'absence
        self.coin = None
        t = min(max(0.0, elapsed), self.offline_cap())
        eff = min(1.0, 0.25 + 0.15 * self.perk("offline") + self.card_value("offline"))
        gain = self.income() * t * eff if self.biome_effect("offline", True) else 0.0
        self.earn(gain)
        self.stats["run_time"] += max(0.0, elapsed)
        if self.challenge:
            self.challenge["time"] += max(0.0, elapsed)
            self.check_challenge()
        self.emit("offline", gain=gain, seconds=t)
        return gain, t

    # ----- automatisation -----
    def automation_on(self, key):
        return self.perk(key) > 0 and bool(self.auto.get(key, True))

    def _auto_tick(self, dt):
        """Fait travailler les automates achetés et activés (seulement quand le jeu est ouvert)."""
        clock = self._auto_clock
        for key, every, work in (("foreman", FOREMAN_INTERVAL, self.foreman_work),
                                 ("architect", 1.0, self.architect_work),
                                 ("accountant", 1.0, self.accountant_work)):
            if not self.automation_on(key):
                clock[key] = 0.0
                continue
            clock[key] += dt
            if clock[key] >= every:
                clock[key] = 0.0
                work()

    def foreman_work(self):
        """Améliore le bâtiment le moins cher, une fois par niveau du Contremaître."""
        done = 0
        for _ in range(self.perk("foreman")):
            built = [(self.upgrade_cost(s), i) for i, s in enumerate(self.slots) if s]
            if not built:
                break
            cost, i = min(built)
            if self.money < cost:
                break
            self.upgrade(i, 1)
            done += 1
        self._inc("auto_upgrades", done)
        return done

    def architect_work(self):
        """Reconstruit, de gauche à droite, les cases mémorisées qui sont encore vides."""
        done = 0
        for i in sorted(self.layout_pending):
            if i >= len(self.slots) or i >= len(self.layout) or not self.layout[i]:
                self.layout_pending.discard(i)
                continue
            if self.slots[i] is not None:
                self.layout_pending.discard(i)
                continue
            bid = self.layout[i]
            if self.building_unlocked(bid) and self.money >= self.build_cost(bid):
                self.build(i, bid)
                done += 1
        self._inc("auto_builds", done)
        return done

    def accountant_threshold(self):
        return max(ACCOUNTANT_MIN_GAIN, self.auto.get("ratio", ACCOUNTANT_RATIOS[0]) * self.stars_total)

    def accountant_work(self):
        gain = self.stars_gain()
        if gain < self.accountant_threshold():
            return 0
        pref = self.auto.get("biome", "plains")
        biome = pref if pref in self.ensure_biome_offers() else "plains"
        gain = self.rebirth(biome)
        if gain:
            self._inc("auto_rebirths")
            self.emit("auto_rebirth", gain=gain, biome=self.biome)
        return gain

    def _remember_layout(self, next_slots):
        """Mémorise la disposition de la partie qui se termine (si elle n'est pas vide)."""
        layout = [s["b"] if s else None for s in self.slots]
        if any(layout):
            self.layout = layout
        self.layout_pending = {i for i, b in enumerate(self.layout) if b and i < next_slots}

    # ----- pièce dorée -----
    def buff_mult(self):
        return FRENZY_MULT if self.buffs.get("frenzy", 0) > 0 else 1

    def next_coin_delay(self):
        lo, hi = COIN_INTERVAL
        return self.rng.uniform(lo, hi) / (1 + 0.1 * self.perk("luck")) / self.biome_effect("coin_rate")

    def tick_coin(self, dt):
        """À appeler seulement quand la barre est visible : fait apparaître et disparaître les pièces."""
        if self.coin:
            self.coin["left"] -= dt
            if self.coin["left"] <= 0:
                i = self.coin["slot"]
                self.coin = None
                self._inc("coins_missed")
                self.emit("coin_missed", i=i)
            return
        self.coin_timer -= dt
        if self.coin_timer > 0 or self.in_challenge("zen") or not self.feature("coins"):
            return
        built = [i for i, s in enumerate(self.slots) if s]
        if not built:
            self.coin_timer = 30.0
            return
        life = float(self.coin_lifetime())
        self.coin = {"slot": self.rng.choice(built), "left": life, "life": life}
        self.coin_timer = self.next_coin_delay()
        self.emit("coin_spawn", i=self.coin["slot"])

    def collect_coin(self, i, effect=None):
        """Ramasse la pièce si elle est sur la case i. Renvoie {"effect", "value"} ou None."""
        if not self.coin or self.coin["slot"] != i:
            return None
        self.coin = None
        if effect is None:
            names, weights = zip(*COIN_EFFECTS)
            effect = self.rng.choices(names, weights)[0]
        if effect == "chest" and not self.feature("cards"):
            effect = "jackpot"
        if effect == "helper" and (not self.slots[i] or self.in_challenge("builder")):
            effect = "jackpot"          # plus de bâtiment sous la pièce
        if effect == "frenzy":
            self.buffs["frenzy"] = float(FRENZY_TIME) * (1.5 if self.challenge_reward("sprint") else 1)
            self._inc("frenzies")
            value = FRENZY_TIME
        elif effect == "jackpot":
            value = self.income() * JACKPOT_TIME * (1 + self.card_value("jackpot")) * self.biome_effect("jackpot")
            self.earn(value)
            self._inc("coin_earned", value)
        elif effect == "helper":
            self.slots[i]["lvl"] += HELPER_LEVELS
            value = HELPER_LEVELS
            self.emit("upgrade", i=i, levels=HELPER_LEVELS)
        elif effect == "chest":
            value = 1
            self.give_chests(1, "coin")
        else:   # shooting_star
            value = max(1, int(self.stars_gain() * SHOOTING_STAR))
            self.stars += value
            self.stars_total += value
        self._inc("coins_clicked")
        self.emit("coin", i=i, effect=effect, value=value)
        return {"effect": effect, "value": value}

    # ----- coffres et cartes -----
    def _register_chests(self):
        self.on("achievement", lambda g, **d: self.give_chests(1, "achievement"))

    def give_chests(self, n, source):
        if n > 0:
            self.chests += n
            self.emit("chests", count=n, source=source)

    @staticmethod
    def chests_for_rebirth(gain):
        """1 coffre par renaissance, +1 par puissance de 10 d'étoiles gagnées."""
        return 1 + int(math.log10(gain)) if gain >= 1 else 0

    def chest_price(self):
        return max(CHEST_MIN_PRICE, self.income() * CHEST_INCOME_SECONDS) * CHEST_PRICE_GROWTH ** self.chests_bought_run

    def buy_chest(self):
        price = self.chest_price()
        if self.money < price:
            return False
        self.money -= price
        self.chests_bought_run += 1
        self._inc("chests_bought")
        self.give_chests(1, "shop")
        return True

    def _roll_rarity(self):
        if self.pity >= PITY - 1:       # filet de sécurité : épique ou mieux
            pool = [r for r in RARITY_ORDER if r in ("epic", "legendary")]
        else:
            pool = RARITY_ORDER
        return self.rng.choices(pool, [RARITIES[r][1] for r in pool])[0]

    def _add_card(self, cid):
        """Ajoute un exemplaire : monte de niveau, ou donne des fragments si la carte est au max."""
        c = CMAP[cid]
        before = self.card_level(cid)
        new = cid not in self.cards
        frags = 0
        if before >= len(c["values"]):
            frags = RARITIES[c["rarity"]][3]
            self.fragments += frags
        else:
            self.cards[cid] = self.cards.get(cid, 0) + 1
        level = self.card_level(cid)
        if new and len(self.equipped) < self.card_slots():
            self.equipped.append(cid)   # première carte obtenue : équipée d'office s'il reste de la place
        self.emit("card", cid=cid, level=level, new=new, fragments=frags)
        return dict(cid=cid, rarity=c["rarity"], level=level, new=new, leveled=level > before,
                    fragments=frags)

    def open_chest(self):
        """Ouvre un coffre : renvoie le résultat (voir _add_card) ou None s'il n'y en a pas."""
        if self.chests < 1:
            return None
        self.chests -= 1
        rarity = self._roll_rarity()
        self.pity = 0 if rarity in ("epic", "legendary") else self.pity + 1
        cid = self.rng.choice([c["id"] for c in CARDS if c["rarity"] == rarity])
        self._inc("chests_opened")
        return self._add_card(cid)

    def craft_cost(self, cid):
        return RARITIES[CMAP[cid]["rarity"]][4]

    def craft(self, cid):
        """Fabrique un exemplaire d'une carte avec des fragments (pas si elle est déjà au max)."""
        c = CMAP[cid]
        if self.card_level(cid) >= len(c["values"]) or self.fragments < self.craft_cost(cid):
            return None
        self.fragments -= self.craft_cost(cid)
        self._inc("cards_crafted")
        return self._add_card(cid)

    def equip(self, cid):
        if cid in self.equipped or cid not in self.cards or len(self.equipped) >= self.card_slots():
            return False
        self.equipped.append(cid)
        self.emit("equip", cid=cid, on=True)
        return True

    def unequip(self, cid):
        if cid not in self.equipped:
            return False
        self.equipped.remove(cid)
        self.emit("equip", cid=cid, on=False)
        return True

    # ----- actions -----
    def build(self, i, bid):
        cost = self.build_cost(bid)
        if self.slots[i] is not None or self.money < cost or not self.building_unlocked(bid):
            return False
        if self.in_challenge("monoculture") and any(s and s["b"] != bid for s in self.slots):
            return False
        self.money -= cost
        self.slots[i] = {"b": bid, "lvl": 1, "spent": cost}
        self.emit("build", i=i, bid=bid)
        return True

    def upgrade(self, i, n=1):
        if self.in_challenge("builder"):
            return 0
        s = self.slots[i]
        done = 0
        while s and done < n and done < 1000:
            cost = self.upgrade_cost(s)
            if self.money < cost:
                break
            self.money -= cost
            s["spent"] += cost
            s["lvl"] += 1
            done += 1
        if done:
            self.emit("upgrade", i=i, levels=done)
        return done

    def upgrade_max_preview(self, i):
        s = self.slots[i]
        money, lvl, n, total = self.money, s["lvl"], 0, 0.0
        while n < 1000:
            c = self.upgrade_cost(s, lvl)
            if money < c:
                break
            money -= c
            total += c
            lvl += 1
            n += 1
        return n, total

    def sell_value(self, i):
        s = self.slots[i]
        return 0.5 * s["spent"] if s else 0

    def sell(self, i):
        s = self.slots[i]
        if s:
            value = self.sell_value(i)
            self.money += value
            self.slots[i] = None
            self.emit("sell", i=i, bid=s["b"], value=value, lvl=s["lvl"])

    def swap(self, i, j):
        if 0 <= j < len(self.slots):
            self.slots[i], self.slots[j] = self.slots[j], self.slots[i]
            self.emit("swap", i=i, j=j)

    def buy_slot(self):
        cost = self.slot_cost()
        if len(self.slots) >= self.max_slots() or self.money < cost:
            return False
        self.money -= cost
        self.slots.append(None)
        self.emit("slot", count=len(self.slots))
        return True

    def click(self):
        if self.in_challenge("zen"):
            return 0
        v = self.click_value()
        self.earn(v)
        self.emit("click", value=v)
        return v

    def rebirth(self, biome="plains"):
        """Renaissance ; biome = un des biomes proposés (ou la Plaine, toujours possible)."""
        gain = self.stars_gain()
        if gain < 1:
            return 0
        self.abandon_challenge()
        if not self.feature("biomes"):
            biome = "plains"
        if biome != "plains" and biome not in self.ensure_biome_offers():
            biome = "plains"
        st = self.stats
        st["best_run_earned"] = max(st["best_run_earned"], self.run_earned)
        if st["fastest_rebirth"] is None or st["run_time"] < st["fastest_rebirth"]:
            st["fastest_rebirth"] = st["run_time"]
        st["run_time"] = 0.0
        self.stars += gain
        self.stars_total += gain
        self.rebirths += 1
        self._enter_biome(biome)        # avant de recréer les cases : l'Archipel en limite le nombre
        self.money = self.start_money()
        self.run_earned = 0.0
        n = min(self.max_slots(), self.start_slots())
        self._remember_layout(n)
        self.slots = [None] * n
        self.chests_bought_run = 0
        self.emit("rebirth", gain=gain)
        self.give_chests(self.chests_for_rebirth(gain), "rebirth")
        return gain

    def transcend(self):
        """Renaissance profonde : étoiles, bonus d'étoiles et renaissances repartent de zéro."""
        gain = self.relics_gain()
        if gain < 1:
            return 0
        self.abandon_challenge()
        gain = self.relics_gain()           # recalculé avec les bonus revenus
        stars = self.transcend_stars()
        st = self.stats
        st["best_run_earned"] = max(st["best_run_earned"], self.run_earned)
        st["run_time"] = 0.0
        self.relics += gain
        self.relics_total += gain
        self.transcendences += 1
        self.perks = ({k: v for k, v in self.perks.items() if k != "prod"}
                      if self.relic("heritage") else {})
        self.stars = 0
        self.stars_total = 0
        self.rebirths = 0
        self._enter_biome("plains")     # une transcendance repart toujours en Plaine
        self.money = self.start_money()
        self.run_earned = 0.0
        n = min(self.max_slots(), self.start_slots())
        self._remember_layout(n)
        self.slots = [None] * n
        self.chests_bought_run = 0
        self.emit("transcend", gain=gain, stars=stars)
        self.give_chests(CHESTS_PER_TRANSCEND, "transcend")
        return gain

    def buy_relic(self, rid):
        if self.challenge or self.relic_maxed(rid) or self.relics < self.relic_cost(rid):
            return False
        self.relics -= self.relic_cost(rid)
        self.relic_perks[rid] = self.relic_perks.get(rid, 0) + 1
        self.emit("relic", rid=rid, level=self.relic_perks[rid])
        return True

    def buy_perk(self, pid):
        if (self.challenge or not self.perk_available(pid) or self.perk_maxed(pid)
                or self.stars < self.perk_cost(pid)):
            return False
        self.stars -= self.perk_cost(pid)
        self.perks[pid] = self.perks.get(pid, 0) + 1
        if pid == "land" and len(self.slots) < self.max_slots():
            self.slots.append(None)
        self.emit("perk", pid=pid, level=self.perks[pid])
        return True

    # ----- sauvegarde -----
    def to_dict(self):
        return dict(money=self.money, run_earned=self.run_earned, total_earned=self.total_earned,
                    stars=self.stars, stars_total=self.stars_total, rebirths=self.rebirths,
                    perks=self.perks, slots=self.slots, stats=self.stats,
                    relics=self.relics, relics_total=self.relics_total,
                    relic_perks=self.relic_perks, transcendences=self.transcendences,
                    achievements=self.achievements, cards=self.cards, equipped=self.equipped,
                    chests=self.chests, fragments=self.fragments, pity=self.pity,
                    chests_bought_run=self.chests_bought_run, forms_seen=self.forms_seen,
                    biome=self.biome, biome_offers=self.biome_offers, biomes_seen=self.biomes_seen,
                    auto=self.auto, layout=self.layout, layout_pending=sorted(self.layout_pending),
                    challenge=self.challenge, challenges_done=self.challenges_done,
                    unlocked=self.unlocked, hints_done=self.hints_done)

    def from_dict(self, d):
        self.money = float(d.get("money", 10))
        self.run_earned = float(d.get("run_earned", 0))
        self.total_earned = float(d.get("total_earned", 0))
        self.stars = int(d.get("stars", 0))
        self.stars_total = int(d.get("stars_total", 0))
        self.rebirths = int(d.get("rebirths", 0))
        self.perks = {k: int(v) for k, v in d.get("perks", {}).items() if k in PMAP}
        self.relics = int(d.get("relics", 0))
        self.relics_total = int(d.get("relics_total", 0))
        self.relic_perks = {k: int(v) for k, v in (d.get("relic_perks") or {}).items() if k in RMAP}
        self.transcendences = int(d.get("transcendences", 0))
        self.achievements = {k: float(v) for k, v in (d.get("achievements") or {}).items() if k in AMAP}
        self.biome = d.get("biome") if d.get("biome") in BIOME_MAP else "plains"
        self.biome_offers = [b for b in (d.get("biome_offers") or []) if b in BIOME_MAP and b != "plains"]
        self.biomes_seen = [b for b in (d.get("biomes_seen") or []) if b in BIOME_MAP]
        self.auto = dict(AUTO_DEFAULTS)
        self.auto.update({k: v for k, v in (d.get("auto") or {}).items() if k in AUTO_DEFAULTS})
        self.layout = [b if b in BMAP else None for b in (d.get("layout") or [])]
        self.layout_pending = {int(i) for i in (d.get("layout_pending") or [])}
        ch = d.get("challenge")
        self.challenge = ({"id": ch["id"], "time": float(ch.get("time", 0))}
                          if isinstance(ch, dict) and ch.get("id") in CHMAP else None)
        self.challenges_done = {k: float(v) for k, v in (d.get("challenges_done") or {}).items() if k in CHMAP}
        self.unlocked = {k: float(v) for k, v in (d.get("unlocked") or {}).items()}
        self.hints_done = [h for h in (d.get("hints_done") or []) if isinstance(h, str)]
        self.cards = {k: int(v) for k, v in (d.get("cards") or {}).items() if k in CMAP and int(v) > 0}
        self.equipped = [c for c in (d.get("equipped") or []) if c in self.cards][:self.card_slots()]
        self.chests = int(d.get("chests", 0))
        self.fragments = int(d.get("fragments", 0))
        self.pity = int(d.get("pity", 0))
        self.chests_bought_run = int(d.get("chests_bought_run", 0))
        self.forms_seen = [f for f in (d.get("forms_seen") or []) if f in FORMS]
        slots = []
        for s in d.get("slots", [])[:self.max_slots()]:
            if isinstance(s, dict) and s.get("b") in BMAP:
                slot = {"b": s["b"], "lvl": max(1, int(s.get("lvl", 1))), "spent": float(s.get("spent", 0))}
                t = min(int(s.get("t", 0)), len(EVOLUTIONS.get(s["b"], [])))
                if t > 0:
                    slot["t"] = t
                slots.append(slot)
            else:
                slots.append(None)
        self.slots = slots or [None] * BASE_SLOTS
        self.stats = dict(STAT_DEFAULTS)
        self.stats.update({k: v for k, v in (d.get("stats") or {}).items() if k in STAT_DEFAULTS})
