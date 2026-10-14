"""Panneau ⭐ : onglets Étoiles, Reliques, Succès, Cartes et Défis.

Chaque onglet suit la même hiérarchie : chiffres clés en haut (cartes), action principale,
puis sections (boutique, collection…). Couleurs : voir theme.py.
"""
import math
import time
import tkinter as tk

from . import anim
from .achievements import ACH_BONUS, ACHIEVEMENTS, AMAP, CATEGORIES
from .cards import CARD_SLOTS, CARDS, CMAP, LEVEL_COPIES, PITY, RARITIES, RARITY_ORDER, describe
from .challenges import CHALLENGES, CHMAP
from .content import (BIOME_MAP, BUILDINGS, PERKS, PMAP, RELIC_BONUS, RELICS, RMAP, STAR_UNIT,
                      TRANSCEND_MIN)
from .theme import (BG, BG2, BG3, BORDER, CORAL, DIM, FG, GOLD, GREEN, INFO, MUTED, ORANGE, RED, STAR,
                    VIOLET, ACCENT, Bar, Caption, Fonts, Pill, kpi_row, rrect, section, shade,
                    style_button, tint)
from .unlocks import TAB_UNLOCK
from .util import fmt, fmt_mult, fmt_time

# Effet actuel d'un bonus, affiché sous sa description dès le niveau 1
PERK_EFFECT = {
    "prod": lambda l: f"+{25 * l} % de revenus",
    "start": lambda l: f"départ avec {fmt(10 * 10 ** l)}",
    "land": lambda l: f"+{l} case{'s' if l > 1 else ''} au départ",
    "deal": lambda l: f"−{5 * l} % sur les bâtiments",
    "click": lambda l: f"clic = {0.25 + l:g} s de revenus",
    "offline": lambda l: f"{min(100, 25 + 15 * l)} % des gains hors-ligne",
    "luck": lambda l: f"pièces {10 * l} % plus fréquentes",
    "foreman": lambda l: f"{l} amélioration{'s' if l > 1 else ''} toutes les 5 s",
    "architect": lambda l: "au travail",
    "accountant": lambda l: "au travail",
}
RELIC_EFFECT = {
    "cosmos": lambda l: f"revenus x{2 ** l}",
    "echo": lambda l: f"+{10 + 2 * l} % par étoile",
    "heritage": lambda l: "bonus d'étoiles conservés",
    "horizon": lambda l: f"{16 + l} cases maximum",
    "warp": lambda l: f"+{4 * l} h de hors-ligne",
    "atlas": lambda l: f"{3 + l} biomes proposés",
}


class ShopRow:
    """Ligne de boutique : icône | nom + niveau, description, effet actuel | bouton prix."""

    def __init__(self, panel, parent, row, item, buy):
        s, f = panel.s, panel.f
        self.frame = tk.Frame(parent, bg=BG)
        self.frame.grid(row=row, column=0, sticky="ew", pady=round(3 * s))
        tk.Label(self.frame, text=item["icon"], font=f.emoji(18), fg=FG, bg=BG, width=2) \
            .pack(side="left", padx=(0, round(8 * s)))
        self.btn = tk.Button(self.frame, font=f(11, True), relief="flat", bd=0, cursor="hand2", width=9,
                             pady=round(3 * s), command=lambda: buy(item["id"]))
        self.btn.pack(side="right", padx=(round(8 * s), 0))
        txt = tk.Frame(self.frame, bg=BG)
        txt.pack(side="left", fill="x", expand=True)
        top = tk.Frame(txt, bg=BG)
        top.pack(fill="x")
        tk.Label(top, text=item["name"], font=f(12, True), fg=FG, bg=BG).pack(side="left")
        self.level = Pill(top, s)
        self.level.pack(side="left", padx=(round(6 * s), 0))
        tk.Label(txt, text=item["desc"], font=f(10), fg=MUTED, bg=BG, anchor="w").pack(fill="x")
        self.effect = tk.Label(txt, font=f(10, True), fg=GREEN, bg=BG, anchor="w")
        self.effect.pack(fill="x")

    def update(self, level, maxv, cost, wallet, icon, color, effect, locked=False):
        self.level.set(f"Nv {level}" + (f"/{maxv}" if maxv else ""), GREEN if level else MUTED)
        self.effect.config(text=f"Actuel : {effect}" if level else "")
        if maxv is not None and level >= maxv:
            style_button(self.btn, "MAX", False, BG3)
        else:
            style_button(self.btn, f"{fmt(cost)} {icon}", wallet >= cost and not locked, color)


class RebirthPanel:
    TABS = (("rebirth", "⭐ Étoiles", STAR), ("transcend", "🌌 Reliques", VIOLET),
            ("ach", "🏆 Succès", GOLD), ("cards", "🎴 Cartes", ORANGE), ("chal", "⚔ Défis", CORAL))
    MIN_WIDTH = 500         # même largeur pour tous les onglets : rien ne saute quand on change

    def __init__(self, app, tab="rebirth"):
        self.app = app
        s = self.s = app.scale
        f = self.f = Fonts(s)
        t = self.win = tk.Toplevel(app.root)
        t.overrideredirect(True)
        t.attributes("-topmost", True)
        t.configure(bg=BORDER)
        t._lock = True
        body = tk.Frame(t, bg=BG, padx=round(16 * s), pady=round(12 * s))
        body.pack(padx=1, pady=1)

        head = self.head = tk.Frame(body, bg=BG)
        head.pack(fill="x")
        self.tab_lbls = {}
        for key, text, _ in self.TABS:
            lbl = tk.Label(head, text=text, font=f(14, True), bg=BG, cursor="hand2")
            lbl.bind("<Button-1>", lambda e, k=key: self.show(k))
            lbl.bind("<Enter>", lambda e, w=lbl: w.config(fg=FG) if w is not self.tab_lbls.get(self.tab) else None)
            lbl.bind("<Leave>", lambda e: self.refresh_tabs())
            self.tab_lbls[key] = lbl
        close = tk.Label(head, text="✕", font=f(15), fg=MUTED, bg=BG, cursor="hand2")
        close.pack(side="right", padx=(round(10 * s), 0), pady=(0, round(6 * s)))
        close.bind("<Button-1>", lambda e: app.close_panel())
        close.bind("<Enter>", lambda e: close.config(fg=RED))
        close.bind("<Leave>", lambda e: close.config(fg=MUTED))
        self.indicator = tk.Frame(head, bg=STAR, height=max(2, round(2 * s)))
        self.ind = None
        tk.Frame(body, bg=BORDER, height=1).pack(fill="x")

        # contenu défilant (molette) : le panneau ne dépasse jamais de l'écran
        view = tk.Frame(body, bg=BG)
        view.pack(fill="x", pady=(round(2 * s), 0))
        self.canvas = tk.Canvas(view, bg=BG, highlightthickness=0, bd=0)
        self.canvas.pack(side="left")
        self.sbar = tk.Canvas(view, width=max(3, round(5 * s)), bg=BG, highlightthickness=0, bd=0)
        self.sbar.pack(side="left", fill="y", padx=(round(6 * s), 0))
        self.content = tk.Frame(self.canvas, bg=BG)
        self.canvas.create_window(0, 0, window=self.content, anchor="nw")
        tk.Frame(self.content, bg=BG, width=round(self.MIN_WIDTH * s), height=1).pack()
        self.scroll = self.scroll_target = 0.0
        self.overflow = 0
        self._fit = None

        host = tk.Frame(self.content, bg=BG)
        host.pack(fill="x")
        self.pages = {k: tk.Frame(host, bg=BG) for k, _, _ in self.TABS}
        self._build_rebirth(self.pages["rebirth"])
        self._build_transcend(self.pages["transcend"])
        self._build_achievements(self.pages["ach"])
        self._build_cards(self.pages["cards"])
        self._build_challenges(self.pages["chal"])
        self._build_stats(self.content)

        self.confirm = {"rebirth": 0.0, "transcend": 0.0}
        self.tab = None
        self.show(tab)

    # ======================================================================== onglet Étoiles
    def _cta(self, page):
        """Bouton d'action principal de l'onglet."""
        btn = tk.Button(page, font=self.f(14, True), relief="flat", bd=0, cursor="hand2", pady=round(7 * self.s))
        btn.pack(fill="x", pady=(round(10 * self.s), 0))
        note = tk.Label(page, font=self.f(10), fg=MUTED, bg=BG, anchor="w", justify="left")
        note.pack(fill="x", pady=(round(3 * self.s), 0))
        return btn, note

    def _progress(self, page, color, top=10):
        cap = Caption(page, self.s)
        cap.frame.pack(fill="x", pady=(round(top * self.s), round(3 * self.s)))
        bar = Bar(page, self.s, color, height=6, width=self.MIN_WIDTH)
        bar.c.pack(fill="x")
        return cap, bar

    def _shop(self, page, title, items, buy):
        section(page, self.s, title)
        note = tk.Label(page, font=self.f(10), fg=MUTED, bg=BG, anchor="w", justify="left")
        note.pack(fill="x", pady=(0, round(4 * self.s)))
        box = tk.Frame(page, bg=BG)
        box.pack(fill="x")
        box.columnconfigure(0, weight=1)
        rows = {it["id"]: ShopRow(self, box, r, it, buy) for r, it in enumerate(items)}
        return note, rows

    def _build_rebirth(self, page):
        self.k_stars, self.k_sbonus, self.k_rebirths = kpi_row(page, self.s, [
            ("⭐", "À dépenser", STAR), ("📈", "Bonus des étoiles", GREEN), ("🔁", "Renaissances", FG)])
        self.rb_cap, self.rb_bar = self._progress(page, STAR)
        self.rb, self.rb_note = self._cta(page)
        self.rb.config(command=lambda: self.click("rebirth"))
        self.biome_box = tk.Frame(page, bg=BG)      # affiché seulement pendant le choix du biome
        self.choosing = False
        self.star_note, self.rows = self._shop(page, "Boutique d'étoiles", PERKS, self.buy)
        self.perk_teaser = tk.Label(page, font=self.f(10), fg=DIM, bg=BG, anchor="w")
        self.perk_teaser.pack(fill="x", pady=(round(4 * self.s), 0))
        self._perks_shown = None

    def _biome_card(self, parent, bid, row, col):
        s, f = self.s, self.f
        b = BIOME_MAP[bid]
        color = b["color"] or GREEN
        card = tk.Frame(parent, bg=BG2, highlightthickness=2, highlightbackground=color, cursor="hand2")
        card.grid(row=row, column=col, sticky="nsew", padx=round(3 * s), pady=round(3 * s))
        head = tk.Label(card, text=f"{b['icon']}  {b['name']}", font=f(13, True), fg=color, bg=BG2,
                        anchor="w", cursor="hand2")
        head.pack(fill="x", padx=round(8 * s), pady=(round(5 * s), 0))
        labels = [card, head]
        for line in b["desc"]:              # avantage en vert, inconvénient en rouge
            bad = "−" in line or "Aucun gain" in line or "maximum" in line
            col_ = RED if bad else (GREEN if bid != "plains" else MUTED)
            lab = tk.Label(card, text=("▼ " if bad else "▲ ") + line if bid != "plains" else line,
                           font=f(11), fg=col_, bg=BG2, anchor="w", justify="left", cursor="hand2")
            lab.pack(fill="x", padx=round(8 * s))
            labels.append(lab)
        tk.Frame(card, bg=BG2, height=round(5 * s)).pack()
        for w in labels:
            w.bind("<Button-1>", lambda e, bid=bid: self.choose_biome(bid))
            w.bind("<Enter>", lambda e, ws=labels: [x.config(bg=BG3) for x in ws], add="+")
            w.bind("<Leave>", lambda e, ws=labels: [x.config(bg=BG2) for x in ws], add="+")

    def open_biome_choice(self):
        s = self.s
        for w in self.biome_box.winfo_children():
            w.destroy()
        section(self.biome_box, s, "Choisis le biome de ta prochaine partie", top=10)
        grid = tk.Frame(self.biome_box, bg=BG)
        grid.pack(fill="x")
        grid.columnconfigure(0, weight=1, uniform="b")
        grid.columnconfigure(1, weight=1, uniform="b")
        for k, bid in enumerate(self.app.g.ensure_biome_offers() + ["plains"]):
            self._biome_card(grid, bid, k // 2, k % 2)
        self.biome_box.pack(fill="x", after=self.rb_note)
        self.choosing = True

    def close_biome_choice(self):
        self.biome_box.pack_forget()
        self.choosing = False

    def choose_biome(self, bid):
        self.close_biome_choice()
        self.app.do_rebirth(bid)
        self.refresh()

    def refresh_rebirth(self, g):
        gain = g.stars_gain()
        pct = g.star_bonus() * 100
        self.k_stars.set(fmt(g.stars), f"gagnées au total : {fmt(g.stars_total)}")
        self.k_sbonus.set(f"+{fmt(g.stars_total * pct)} %", f"+{pct:g} % par étoile gagnée")
        b = g.biome_data()
        self.k_rebirths.set(str(g.rebirths), f"{b['icon']} {b['name']}" if g.feature("biomes") else
                            f"toutes : {g.stats['rebirths_total']}")
        raw = math.sqrt(max(0.0, g.run_earned) / STAR_UNIT) * g.star_gain_mult()
        frac = raw - math.floor(raw)
        if gain < 1:
            self.rb_cap.set("Vers ta première étoile" if not g.stars_total else "Vers la prochaine étoile",
                            f"{fmt(g.run_earned)} / {fmt(g.next_star_at())}", STAR)
        else:
            self.rb_cap.set(f"Prochaine étoile : {frac * 100:.0f} %", f"+{fmt(gain)} ⭐ prêtes", STAR)
        self.rb_bar.set(frac if gain else g.run_earned / g.next_star_at())
        if gain >= 1:
            if self.choosing:
                style_button(self.rb, "Annuler", True, RED)
            elif not g.feature("biomes") and time.time() < self.confirm["rebirth"]:
                style_button(self.rb, "Sûr ? Re-clique pour renaître", True, RED)
            else:
                style_button(self.rb, f"Renaître   +{fmt(gain)} ⭐", True, "#b8860b")
            if self.choosing:
                note = "Clique sur un biome ci-dessous pour renaître."
            else:
                note = ("Argent et bâtiments repartent de zéro ; étoiles et bonus restent."
                        + ("  Tu choisiras le biome." if g.feature("biomes") else ""))
            self.rb_note.config(text=note, fg=MUTED)
        else:
            if self.choosing:
                self.close_biome_choice()
            style_button(self.rb, f"Renaissance dès {fmt(STAR_UNIT)} gagnés", False, BG3)
            self.rb_note.config(text="Une renaissance rapporte des étoiles : chacune = revenus bonus pour toujours.",
                                fg=DIM)
        self.star_note.config(text=f"Dépenser une étoile ne fait pas perdre son bonus de +{pct:g} %.")
        shown = tuple(pid for pid in self.rows if g.perk_available(pid))
        if shown != self._perks_shown:          # un bonus vient d'être débloqué : on l'affiche
            for pid, row in self.rows.items():
                row.frame.grid() if pid in shown else row.frame.grid_remove()
            self._perks_shown = shown
        hidden = len(self.rows) - len(shown)
        self.perk_teaser.config(text=(f"🔒  {hidden} autres bonus arriveront avec tes prochaines renaissances."
                                      if hidden > 1 else "🔒  Un autre bonus arrivera avec une prochaine renaissance.")
                                if hidden else "")
        for pid in shown:
            p = PMAP[pid]
            lvl = g.perks.get(pid, 0)
            self.rows[pid].update(lvl, p["max"], g.perk_cost(pid), g.stars, "⭐", ACCENT,
                                  PERK_EFFECT[pid](lvl) if lvl else "", locked=bool(g.challenge))

    # ======================================================================== onglet Reliques
    def _build_transcend(self, page):
        s, f = self.s, self.f
        self.t_locked = tk.Frame(page, bg=BG)
        card = tk.Frame(self.t_locked, bg=BG2, padx=round(12 * s), pady=round(10 * s))
        card.pack(fill="x", pady=(round(10 * s), 0))
        tk.Label(card, text="🔒  Transcendance", font=f(14, True), fg=VIOLET, bg=BG2).pack(anchor="w")
        tk.Label(card, text="Une renaissance plus profonde : étoiles et renaissances repartent de zéro,\n"
                            "en échange de reliques ◆ qui donnent des bonus pour toujours.",
                 font=f(11), fg=MUTED, bg=BG2, justify="left").pack(anchor="w", pady=(round(2 * s), 0))
        self.tl_cap = Caption(card, s)
        self.tl_cap.frame.pack(fill="x", pady=(round(8 * s), round(3 * s)))
        self.tl_bar = Bar(card, s, VIOLET, height=6, width=self.MIN_WIDTH - 30)
        self.tl_bar.c.pack(fill="x")
        self.tl_next = tk.Label(card, font=f(11), fg=MUTED, bg=BG2, anchor="w")
        self.tl_next.pack(fill="x", pady=(round(6 * s), 0))

        self.t_open = tk.Frame(page, bg=BG)
        self.k_relics, self.k_rbonus, self.k_trans = kpi_row(self.t_open, s, [
            ("◆", "À dépenser", VIOLET), ("📈", "Bonus des reliques", GREEN), ("🌌", "Transcendances", FG)])
        self.tr_cap, self.tr_bar = self._progress(self.t_open, VIOLET)
        self.tb, self.tb_note = self._cta(self.t_open)
        self.tb.config(command=lambda: self.click("transcend"))
        self.relic_note, self.relic_rows = self._shop(self.t_open, "Boutique de reliques", RELICS, self.buy_relic)

    def refresh_transcend(self, g):
        stars = g.transcend_stars()
        pending = g.stars_gain()
        nxt = next((b for b in BUILDINGS if not g.building_unlocked(b["id"])), None)
        unlock = (f"Prochain bâtiment : {nxt['icon']} {nxt['name']} (transcendance n°{nxt['transcend']})"
                  if nxt else "Tous les bâtiments sont débloqués")
        if stars < TRANSCEND_MIN and not g.transcendences:
            self.t_open.pack_forget()
            self.t_locked.pack(fill="x")
            self.tl_cap.set("Étoiles gagnées" + (f" (dont +{fmt(pending)} en attente)" if pending else ""),
                            f"{fmt(stars)} / {fmt(TRANSCEND_MIN)}", VIOLET)
            self.tl_bar.set(math.log10(1 + stars) / math.log10(1 + TRANSCEND_MIN))
            self.tl_next.config(text=unlock)
            return
        self.t_locked.pack_forget()
        self.t_open.pack(fill="x")
        gain = g.relics_gain()
        self.k_relics.set(fmt(g.relics), f"gagnées au total : {fmt(g.relics_total)}")
        self.k_rbonus.set(f"+{fmt(g.relics_total * RELIC_BONUS * 100)} %", f"+{RELIC_BONUS * 100:g} % par relique")
        self.k_trans.set(str(g.transcendences), unlock.replace("Prochain bâtiment : ", "prochain : "))
        nxt_at = g.next_relic_at()
        self.tr_cap.set("Étoiles comptées" + (f" (dont +{fmt(pending)} en attente)" if pending else ""),
                        f"{fmt(stars)} / {fmt(nxt_at)}", VIOLET)
        self.tr_bar.set(math.log10(1 + stars) / math.log10(1 + nxt_at))
        kept = "Productivité" if g.relic("heritage") else "bonus d'étoiles"
        if gain >= 1:
            if time.time() < self.confirm["transcend"]:
                style_button(self.tb, "Sûr ? Étoiles et renaissances repartent de zéro", True, RED)
            else:
                style_button(self.tb, f"Transcender   +{fmt(gain)} ◆", True, "#7b4fd6")
        else:
            style_button(self.tb, f"🔒  {fmt(TRANSCEND_MIN)} étoiles requises", False, BG3)
        self.tb_note.config(text=f"Remet à zéro : argent, étoiles, {kept}, renaissances.")
        self.relic_note.config(text=f"Chaque relique gagnée donne +{RELIC_BONUS * 100:g} % de revenus, même dépensée.")
        for rid, row in self.relic_rows.items():
            r = RMAP[rid]
            lvl = g.relic_perks.get(rid, 0)
            row.update(lvl, r["max"], g.relic_cost(rid), g.relics, "◆", ACCENT,
                       RELIC_EFFECT[rid](lvl) if lvl else "", locked=bool(g.challenge))

    # ======================================================================== onglet Succès
    def _build_achievements(self, page):
        s, f = self.s, self.f
        self.k_ach, self.k_abonus, self.k_secret = kpi_row(page, s, [
            ("🏆", "Débloqués", GOLD), ("📈", "Bonus des succès", GREEN), ("❔", "Secrets trouvés", VIOLET)])
        self.ach_cap, self.ach_bar = self._progress(page, GOLD)
        section(page, s, "Collection")
        grid = tk.Frame(page, bg=BG)
        grid.pack(fill="x")
        self.ach_tiles = {}
        for r, cat in enumerate(CATEGORIES):
            tk.Label(grid, text=cat, font=f(10), fg=MUTED, bg=BG, anchor="w") \
                .grid(row=r, column=0, sticky="w", padx=(0, round(10 * s)))
            col = 1
            for a in ACHIEVEMENTS:
                if a["cat"] != cat:
                    continue
                tile = tk.Label(grid, font=f.emoji(14), width=2, bd=0)
                tile.grid(row=r, column=col, padx=round(2 * s), pady=round(2 * s))
                tile.bind("<Enter>", lambda e, aid=a["id"]: self.ach_detail(aid))
                tile.bind("<Leave>", lambda e: self.ach_detail(None))
                self.ach_tiles[a["id"]] = tile
                col += 1
        # détail à hauteur fixe : survoler une icône ne fait jamais bouger le panneau
        det = tk.Frame(page, bg=BG2, padx=round(10 * s), pady=round(7 * s))
        det.pack(fill="x", pady=(round(10 * s), 0))
        self.ach_name = tk.Label(det, font=f(12, True), bg=BG2, anchor="w")
        self.ach_name.pack(fill="x")
        self.ach_desc = tk.Label(det, font=f(11), fg=FG, bg=BG2, anchor="nw", justify="left",
                                 wraplength=round((self.MIN_WIDTH - 30) * s), height=2)
        self.ach_desc.pack(fill="x")
        self.ach_meta = tk.Label(det, font=f(10), fg=DIM, bg=BG2, anchor="w")
        self.ach_meta.pack(fill="x")
        self.ach_detail(None)

    def ach_detail(self, aid):
        g = self.app.g
        if aid is None:
            self.ach_name.config(text="Survole une icône", fg=MUTED)
            self.ach_desc.config(text="Chaque succès débloqué donne +2 % de revenus, pour toujours.")
            self.ach_meta.config(text="")
            return
        a = AMAP[aid]
        got = g.achievements.get(aid)
        if got:
            self.ach_name.config(text=f"{a['icon']}  {a['name']}", fg=GOLD)
            self.ach_desc.config(text=a["desc"])
            self.ach_meta.config(text="Débloqué le " + time.strftime("%d/%m/%Y à %H:%M", time.localtime(got))
                                      + f"  ·  +{ACH_BONUS * 100:g} % de revenus")
        elif a["secret"]:
            self.ach_name.config(text="❔  Succès secret", fg=VIOLET)
            self.ach_desc.config(text="À toi de le découvrir…")
            self.ach_meta.config(text=a["cat"])
        else:
            self.ach_name.config(text=f"🔒  {a['name']}", fg=FG)
            self.ach_desc.config(text=a["desc"])
            self.ach_meta.config(text=f"{a['cat']}  ·  pas encore débloqué")

    def refresh_achievements(self, g):
        n, total = len(g.achievements), len(ACHIEVEMENTS)
        secrets = [a for a in ACHIEVEMENTS if a["secret"]]
        found = sum(1 for a in secrets if a["id"] in g.achievements)
        self.k_ach.set(f"{n}/{total}", f"{n * 100 // total} % de la collection")
        self.k_abonus.set(f"+{(g.achievement_mult() - 1) * 100:.0f} %", f"+{ACH_BONUS * 100:g} % par succès")
        self.k_secret.set(f"{found}/{len(secrets)}", "bien cachés…")
        self.ach_cap.set("Progression de la collection", f"{n}/{total}", GOLD)
        self.ach_bar.set(n / total)
        for aid, tile in self.ach_tiles.items():
            a = AMAP[aid]
            if aid in g.achievements:
                tile.config(text=a["icon"], bg="#4a3d12", fg=GOLD)
            else:
                tile.config(text="❔" if a["secret"] else a["icon"], bg=BG2, fg="#55556a")

    # ======================================================================== onglet Cartes
    def _card_tile(self, parent, cid=None):
        """Petite tuile de carte : icône + niveau, bordure à la couleur de la rareté."""
        s, f = self.s, self.f
        fr = tk.Frame(parent, bg=BG2, highlightthickness=2, highlightbackground=BORDER, cursor="hand2")
        icon = tk.Label(fr, font=f.emoji(16), bg=BG2, width=2, cursor="hand2")
        icon.pack(padx=round(3 * s), pady=(round(2 * s), 0))
        lvl = tk.Label(fr, font=f(10, True), bg=BG2, cursor="hand2")
        lvl.pack(pady=(0, round(1 * s)))
        fr.cid = cid
        for w in (fr, icon, lvl):
            w.bind("<Button-1>", lambda e, fr=fr: self.select_card(fr.cid))
        fr.icon, fr.lvl = icon, lvl
        return fr

    def _build_cards(self, page):
        s, f = self.s, self.f
        self.k_chests, self.k_frags, self.k_pity = kpi_row(page, s, [
            ("🎁", "Coffres", ORANGE), ("🔹", "Fragments", INFO), ("🎯", "Épique garanti", VIOLET)])
        btns = tk.Frame(page, bg=BG)
        btns.pack(fill="x", pady=(round(10 * s), 0))
        self.btn_open1 = tk.Button(btns, font=f(13, True), relief="flat", bd=0, cursor="hand2",
                                   pady=round(6 * s), command=lambda: self.open_chests(1))
        self.btn_open1.pack(side="left", fill="x", expand=True)
        self.btn_open_all = tk.Button(btns, font=f(13, True), relief="flat", bd=0, cursor="hand2",
                                      pady=round(6 * s), command=lambda: self.open_chests(200))
        self.btn_open_all.pack(side="left", fill="x", expand=True, padx=(round(6 * s), 0))
        self.btn_buy_chest = tk.Button(page, font=f(11, True), relief="flat", bd=0, cursor="hand2",
                                       pady=round(4 * s), command=self.buy_chest)
        self.btn_buy_chest.pack(fill="x", pady=(round(6 * s), 0))
        self.card_result = tk.Label(page, font=f(13, True), fg=MUTED, bg=BG2, justify="left", anchor="w",
                                    padx=round(10 * s), pady=round(7 * s), height=2,
                                    wraplength=round((self.MIN_WIDTH - 20) * s),
                                    text="Ouvre un coffre pour découvrir une carte.")
        self.card_result.pack(fill="x", pady=(round(8 * s), 0))

        self.equip_title = section(page, s, "Cartes équipées")
        self.equip_row = tk.Frame(page, bg=BG)
        self.equip_row.pack(anchor="w")
        self.equip_tiles = [self._card_tile(self.equip_row) for _ in range(CARD_SLOTS + 2)]
        self.equip_note = tk.Label(page, font=f(10), fg=DIM, bg=BG, anchor="w")
        self.equip_note.pack(fill="x", pady=(round(3 * s), 0))

        self.coll_title = section(page, s, "Collection")
        grid = tk.Frame(page, bg=BG)
        grid.pack(fill="x")
        self.coll_tiles = {}
        for r, rarity in enumerate(RARITY_ORDER):
            name, _, color, _, _ = RARITIES[rarity]
            tk.Label(grid, text=name, font=f(10, True), fg=color, bg=BG, anchor="w") \
                .grid(row=r, column=0, sticky="w", padx=(0, round(10 * s)))
            col = 1
            for c in CARDS:
                if c["rarity"] != rarity:
                    continue
                tile = self._card_tile(grid, c["id"])
                tile.grid(row=r, column=col, padx=round(2 * s), pady=round(2 * s))
                self.coll_tiles[c["id"]] = tile
                col += 1

        det = tk.Frame(page, bg=BG2, padx=round(10 * s), pady=round(8 * s))
        det.pack(fill="x", pady=(round(10 * s), 0))
        top = tk.Frame(det, bg=BG2)
        top.pack(fill="x")
        self.cd_name = tk.Label(top, font=f(13, True), fg=FG, bg=BG2)
        self.cd_name.pack(side="left")
        self.cd_rarity = Pill(top, s)
        self.cd_level = Pill(top, s)
        self.cd_desc = tk.Label(det, font=f(11), fg=FG, bg=BG2, anchor="nw", justify="left", height=2,
                                wraplength=round((self.MIN_WIDTH - 30) * s))
        self.cd_desc.pack(fill="x", pady=(round(3 * s), 0))
        self.cd_next = tk.Label(det, font=f(10), fg=MUTED, bg=BG2, anchor="nw", justify="left", height=2,
                                wraplength=round((self.MIN_WIDTH - 30) * s))
        self.cd_next.pack(fill="x")
        acts = tk.Frame(det, bg=BG2)
        acts.pack(fill="x", pady=(round(6 * s), 0))
        self.btn_equip = tk.Button(acts, font=f(12, True), relief="flat", bd=0, cursor="hand2", width=14,
                                   command=self.toggle_equip)
        self.btn_equip.pack(side="left")
        self.btn_craft = tk.Button(acts, font=f(12, True), relief="flat", bd=0, cursor="hand2",
                                   command=self.craft_card)
        self.btn_craft.pack(side="left", padx=(round(6 * s), 0))
        self.selected_card = None

    def select_card(self, cid):
        if cid:
            self.selected_card = cid
            self.refresh()

    def open_chests(self, n):
        g = self.app.g
        if self.app.anim.running("chest_reveal"):
            return                      # un coffre est déjà en train de s'ouvrir
        results = []
        while g.chests > 0 and len(results) < n:
            results.append(g.open_chest())
        if not results:
            return
        if len(results) == 1 and self.app.anim_on():
            # un peu de suspense : plus long pour un épique ou un légendaire
            rarity = results[0]["rarity"]
            wait = {"common": 0.35, "rare": 0.5, "epic": 0.8, "legendary": 1.2}[rarity]
            dots = ["🎁  Ouverture", "🎁  Ouverture.", "🎁  Ouverture..", "🎁  Ouverture..."]

            def tease(p):
                self.card_result.config(text=dots[int(p * 7) % 4],
                                        fg=anim.lerp_color(MUTED, RARITIES[rarity][2], p * 0.5))
            self.app.anim.tween("chest_reveal", wait, tease, ease=anim.linear,
                                on_done=lambda: self.show_chest_results(results))
            self.app.after_change()
            return
        self.show_chest_results(results)

    def show_chest_results(self, results):
        best = max(results, key=lambda r: RARITY_ORDER.index(r["rarity"]))
        color = RARITIES[best["rarity"]][2]
        if len(results) == 1:
            r = results[0]
            c = CMAP[r["cid"]]
            text = f"{RARITIES[r['rarity']][0].upper()}  ·  {c['icon']} {c['name']}"
            if r["new"]:
                text += "\nNouvelle carte !"
            elif r["leveled"]:
                text += f"\nNiveau {r['level']} !"
            if r["fragments"]:
                text += f"\nDéjà au max : +{r['fragments']} 🔹"
            self.selected_card = r["cid"]
        else:
            counts = {}
            for r in results:
                counts[r["rarity"]] = counts.get(r["rarity"], 0) + 1
            parts = [f"{counts[k]} {RARITIES[k][0].lower()}{'s' if counts[k] > 1 else ''}"
                     for k in RARITY_ORDER if k in counts]
            news = [CMAP[r["cid"]]["name"] for r in results if r["new"]]
            frags = sum(r["fragments"] for r in results)
            text = f"{len(results)} coffres : " + ", ".join(parts)
            extra = []
            if news:
                extra.append("nouvelles : " + ", ".join(news))
            if frags:
                extra.append(f"+{frags} 🔹")
            if extra:
                text += "\n" + "  ·  ".join(extra)
            self.selected_card = best["cid"]
        self.card_result.config(text=text, fg=color)
        if self.app.anim_on():      # révélation : du blanc vers la couleur de la rareté
            self.app.anim.tween("chest_color", 0.6, lambda p: self.card_result.config(
                fg=anim.lerp_color("#ffffff", color, p), bg=anim.lerp_color(shade(color, 0.45), BG2, p)))
        if best["rarity"] == "legendary":
            c = CMAP[best["cid"]]
            self.app.toast(f"✨  LÉGENDAIRE !  {c['icon']} {c['name']}", 6000, RARITIES["legendary"][2],
                           urgent=True)
        self.app.after_change()
        self.app.save()

    def buy_chest(self):
        if self.app.g.buy_chest():
            self.app.after_change()

    def toggle_equip(self):
        g, cid = self.app.g, self.selected_card
        if not cid:
            return
        if cid in g.equipped:
            g.unequip(cid)
        else:
            g.equip(cid)
        self.app.after_change()

    def craft_card(self):
        g, cid = self.app.g, self.selected_card
        if cid and g.craft(cid):
            self.card_result.config(text=f"Fabriqué : {CMAP[cid]['icon']} {CMAP[cid]['name']}",
                                    fg=RARITIES[CMAP[cid]["rarity"]][2])
            self.app.after_change()

    def _paint_tile(self, tile, cid):
        g = self.app.g
        tile.cid = cid
        if not cid:
            tile.config(highlightbackground=BORDER, bg=BG)
            for w in (tile.icon, tile.lvl):
                w.config(bg=BG)
            tile.icon.config(text="＋", fg="#44445a")
            tile.lvl.config(text="", fg=MUTED)
            return
        c = CMAP[cid]
        lvl = g.card_level(cid)
        color = RARITIES[c["rarity"]][2]
        owned = lvl > 0
        bg = BG3 if cid == self.selected_card else BG2
        tile.config(highlightbackground="white" if cid == self.selected_card else (color if owned else BORDER),
                    bg=bg)
        tile.icon.config(text=c["icon"], fg=color if owned else "#4a4a5a", bg=bg)
        maxl = len(c["values"])
        tile.lvl.config(text=("MAX" if lvl >= maxl and maxl > 1 else f"Nv {lvl}") if owned else "—",
                        fg=FG if owned else "#4a4a5a", bg=bg)
        if cid in g.equipped and tile in self.coll_tiles.values():
            tile.lvl.config(fg=GREEN)

    def refresh_cards(self, g):
        nxt = PITY - g.pity
        self.k_chests.set(str(g.chests), "à ouvrir" if g.chests else "succès, renaissances, pièces…")
        self.k_frags.set(str(g.fragments), "doublons au niveau max")
        self.k_pity.set(f"{nxt}", f"coffre{'s' if nxt > 1 else ''} au plus tard")
        style_button(self.btn_open1, "Ouvrir un coffre", g.chests > 0, "#b8860b")
        style_button(self.btn_open_all, f"Tout ouvrir ({g.chests})", g.chests > 1, "#b8860b")
        price = g.chest_price()
        style_button(self.btn_buy_chest, f"Acheter un coffre   {fmt(price)}", g.money >= price, ACCENT)
        n = g.card_slots()
        self.equip_title.config(text=f"CARTES ÉQUIPÉES · {len(g.equipped)}/{n}")
        self.equip_note.config(text="" if n >= CARD_SLOTS + 2 else "+1 emplacement par transcendance (5 max)")
        for k, tile in enumerate(self.equip_tiles):
            if k < n:
                tile.pack(side="left", padx=(0, round(4 * self.s)))
                self._paint_tile(tile, g.equipped[k] if k < len(g.equipped) else None)
            else:
                tile.pack_forget()
        self.coll_title.config(text=f"COLLECTION · {len(g.cards)}/{len(CARDS)}")
        for cid, tile in self.coll_tiles.items():
            self._paint_tile(tile, cid)
        cid = self.selected_card
        if not cid:
            self.cd_name.config(text="Choisis une carte", fg=MUTED)
            self.cd_rarity.pack_forget()
            self.cd_level.pack_forget()
            self.cd_desc.config(text="Clique sur une carte pour la voir, l'équiper ou la fabriquer.")
            self.cd_next.config(text="Doublons = niveau suivant ; au niveau max, ils donnent des 🔹.")
            style_button(self.btn_equip, "Équiper", False, GREEN)
            style_button(self.btn_craft, "Fabriquer", False, ACCENT)
            return
        c = CMAP[cid]
        color = RARITIES[c["rarity"]][2]
        lvl = g.card_level(cid)
        maxl = len(c["values"])
        copies = g.cards.get(cid, 0)
        self.cd_name.config(text=f"{c['icon']}  {c['name']}", fg=color if lvl else FG)
        self.cd_rarity.set(RARITIES[c["rarity"]][0], color)
        self.cd_rarity.pack(side="left", padx=(round(8 * self.s), 0))
        self.cd_level.set(f"Nv {lvl}/{maxl}" if lvl else "Pas obtenue", GREEN if lvl else MUTED)
        self.cd_level.pack(side="left", padx=(round(4 * self.s), 0))
        self.cd_desc.config(text=describe(c, lvl or 1))
        if lvl and lvl < maxl:
            more = LEVEL_COPIES[lvl] - copies
            self.cd_next.config(text=f"Niveau {lvl + 1} ({more} exemplaire{'s' if more > 1 else ''} de plus) : "
                                     f"{describe(c, lvl + 1)}")
        else:
            self.cd_next.config(text="Niveau maximum." if lvl else "Se trouve dans les coffres, ou se fabrique.")
        if cid in g.equipped:
            style_button(self.btn_equip, "Retirer", True, RED)
        else:
            ok = lvl > 0 and len(g.equipped) < g.card_slots()
            label = "Équiper" if lvl else "Pas obtenue"
            if lvl and not ok:
                label = "Emplacements pleins"
            style_button(self.btn_equip, label, ok, GREEN)
        cost = g.craft_cost(cid)
        if lvl >= maxl:
            style_button(self.btn_craft, "Déjà au max", False, ACCENT)
        else:
            style_button(self.btn_craft, f"Fabriquer   {cost} 🔹", g.fragments >= cost, ACCENT)

    # ======================================================================== onglet Défis
    def _build_challenges(self, page):
        s, f = self.s, self.f
        tk.Label(page, text="Une partie à contraintes, « comme au premier jour » : tes bonus permanents sont\n"
                            "suspendus le temps du défi. Réussir = une récompense définitive.",
                 font=f(11), fg=MUTED, bg=BG, justify="left").pack(anchor="w", pady=(round(10 * s), 0))
        self.chal_active = tk.Frame(page, bg=tint(CORAL, 0.14), highlightthickness=1, highlightbackground=CORAL,
                                    padx=round(10 * s), pady=round(8 * s))
        top = tk.Frame(self.chal_active, bg=self.chal_active["bg"])
        top.pack(fill="x")
        Pill(top, s, CORAL, "EN COURS").pack(side="left")
        self.ca_name = tk.Label(top, font=f(13, True), fg=FG, bg=self.chal_active["bg"])
        self.ca_name.pack(side="left", padx=(round(8 * s), 0))
        self.btn_abandon = tk.Button(top, font=f(11, True), relief="flat", bd=0, cursor="hand2", width=11,
                                     command=lambda: self.click_challenge(None))
        self.btn_abandon.pack(side="right")
        self.ca_rule = tk.Label(self.chal_active, font=f(11), fg=MUTED, bg=self.chal_active["bg"], anchor="w")
        self.ca_rule.pack(fill="x", pady=(round(4 * s), 0))
        self.ca_cap = Caption(self.chal_active, s)
        self.ca_cap.frame.pack(fill="x", pady=(round(6 * s), round(3 * s)))
        self.ca_bar = Bar(self.chal_active, s, CORAL, height=6, width=self.MIN_WIDTH - 30)
        self.ca_bar.c.pack(fill="x")
        self.ca_time = tk.Label(self.chal_active, font=f(10), fg=MUTED, bg=self.chal_active["bg"], anchor="w")
        self.ca_time.pack(fill="x", pady=(round(3 * s), 0))

        self.chal_title = section(page, s, "Défis")
        self.chal_list = tk.Frame(page, bg=BG)
        self.chal_list.pack(fill="x")
        self.chal_list.columnconfigure(1, weight=1)
        self.chal_rows = {}
        for r, c in enumerate(CHALLENGES):
            tk.Label(self.chal_list, text=c["icon"], font=f.emoji(18), fg=FG, bg=BG) \
                .grid(row=r, column=0, padx=(0, round(10 * s)), pady=round(5 * s), sticky="n")
            txt = tk.Frame(self.chal_list, bg=BG)
            txt.grid(row=r, column=1, sticky="w", pady=round(4 * s))
            head = tk.Frame(txt, bg=BG)
            head.pack(fill="x")
            name = tk.Label(head, text=c["name"], font=f(12, True), fg=FG, bg=BG)
            name.pack(side="left")
            done = Pill(head, s, GREEN, "✓ Réussi")
            for label, value, color in (("Règle", c["rule"], FG), ("Objectif", c["goal_text"], FG),
                                        ("Récompense", c["reward"], GOLD)):
                line = tk.Frame(txt, bg=BG)
                line.pack(fill="x")
                tk.Label(line, text=label, font=f(10), fg=MUTED, bg=BG, width=10, anchor="w").pack(side="left")
                tk.Label(line, text=value, font=f(10, label == "Récompense"), fg=color, bg=BG).pack(side="left")
            btn = tk.Button(self.chal_list, font=f(11, True), relief="flat", bd=0, cursor="hand2", width=10,
                            command=lambda cid=c["id"]: self.click_challenge(cid))
            btn.grid(row=r, column=2, padx=(round(8 * s), 0))
            self.chal_rows[c["id"]] = (name, done, btn)
        self.chal_confirm = (None, 0.0)

    def click_challenge(self, cid):
        """cid=None : abandonner le défi en cours. Double clic pour confirmer dans les deux cas."""
        g = self.app.g
        key = cid or "abandon"
        if self.chal_confirm[0] == key and time.time() < self.chal_confirm[1]:
            self.chal_confirm = (None, 0.0)
            if cid is None:
                g.abandon_challenge()
            else:
                g.start_challenge(cid)
            self.app.after_change(rebuild=True)
            self.app.save()
        else:
            self.chal_confirm = (key, time.time() + 3)
        self.refresh()

    def refresh_challenges(self, g):
        confirming = self.chal_confirm[0] if time.time() < self.chal_confirm[1] else None
        if g.challenge:
            c = CHMAP[g.challenge["id"]]
            t = g.challenge["time"]
            self.ca_name.config(text=f"{c['icon']}  {c['name']}")
            self.ca_rule.config(text=c["rule"])
            prog = min(1.0, math.log10(1 + max(0.0, g.run_earned)) / math.log10(1 + c["target"]))
            self.ca_cap.set(f"Objectif : {c['goal_text']}", f"{fmt(g.run_earned)} / {fmt(c['target'])}", CORAL)
            self.ca_bar.set(prog)
            if c.get("time_limit"):
                left = max(0, c["time_limit"] - t)
                self.ca_time.config(text=f"⏱ Temps restant : {fmt_time(left)}",
                                    fg=RED if left < 120 else MUTED)
            else:
                self.ca_time.config(text=f"⏱ {fmt_time(t)} de défi", fg=MUTED)
            style_button(self.btn_abandon, "Sûr ?" if confirming == "abandon" else "Abandonner", True, RED)
            self.chal_active.pack(fill="x", pady=(round(10 * self.s), 0), before=self.chal_title.master)
        else:
            self.chal_active.pack_forget()
        done_n = len(g.challenges_done)
        self.chal_title.config(text=f"DÉFIS · {done_n}/{len(CHALLENGES)} RÉUSSIS")
        for cid, (name, done, btn) in self.chal_rows.items():
            ok = cid in g.challenges_done
            if ok:
                done.pack(side="left", padx=(round(8 * self.s), 0))
            else:
                done.pack_forget()
            if g.in_challenge(cid):
                style_button(btn, "En cours", False, BG3)
            elif g.challenge:
                style_button(btn, "Lancer", False, BG3)
            elif confirming == cid:
                style_button(btn, "Sûr ?", True, RED)
            else:
                style_button(btn, "Rejouer" if ok else "Lancer", True, "#555566" if ok else "#9b3b3b")

    # ======================================================================== statistiques
    def _build_stats(self, parent):
        s, f = self.s, self.f
        self.stats_head = tk.Label(parent, font=f(10, True), fg=MUTED, bg=BG, cursor="hand2", anchor="w")
        self.stats_head.pack(fill="x", pady=(round(16 * s), round(4 * s)))
        self.stats_head.bind("<Button-1>", lambda e: self.toggle_stats())
        self.stats_head.bind("<Enter>", lambda e: self.stats_head.config(fg=FG))
        self.stats_head.bind("<Leave>", lambda e: self.stats_head.config(fg=MUTED))
        self.stats_box = tk.Frame(parent, bg=BG)
        self.stats_cells = None

    def toggle_stats(self):
        self.app.settings["stats_open"] = not self.app.settings.get("stats_open", False)
        self.refresh()

    def stats_rows(self, g):
        st = g.stats
        rows = [("Multiplicateur", fmt_mult(g.mult()), GREEN),
                ("Total gagné", fmt(g.total_earned), GOLD),
                ("Temps de jeu", fmt_time(st["play_time"]), FG),
                ("Partie en cours", fmt_time(st["run_time"]), FG),
                ("Meilleur revenu", f"{fmt(st['best_income'])}/s", GREEN),
                ("Renaissance éclair", fmt_time(st["fastest_rebirth"]) if st["fastest_rebirth"] is not None else "—",
                 FG),
                ("Renaissances", str(st["rebirths_total"]), STAR),
                ("Bâtiments construits", str(st["buildings_built"]), FG),
                ("Niveau max", str(st["max_level"]), FG),
                ("Clics", str(st["clicks"]), FG)]
        if g.feature("transcend"):
            rows.append(("Transcendances", str(g.transcendences), VIOLET))
        if g.feature("achievements"):
            rows.append(("Succès", f"{len(g.achievements)}/{len(ACHIEVEMENTS)}", GOLD))
        if g.feature("coins"):
            rows.append(("Pièces ramassées", str(st["coins_clicked"]), GOLD))
        return rows

    def refresh_stats(self, g):
        is_open = self.app.settings.get("stats_open", False)
        self.stats_head.config(text=("▾  " if is_open else "▸  ") + "STATISTIQUES")
        if not is_open:
            self.stats_box.pack_forget()
            return
        self.stats_box.pack(fill="x")
        rows = self.stats_rows(g)
        if self.stats_cells is None or len(self.stats_cells) != len(rows):
            for w in self.stats_box.winfo_children():
                w.destroy()
            self.stats_cells = []
            f, s = self.f, self.s
            for k in range(len(rows)):
                r, c = divmod(k, 2)
                lab = tk.Label(self.stats_box, font=f(10), fg=MUTED, bg=BG, anchor="w")
                lab.grid(row=r, column=c * 2, sticky="w", padx=(0 if c == 0 else round(18 * s), round(8 * s)))
                val = tk.Label(self.stats_box, font=f(11, True), bg=BG, anchor="e")
                val.grid(row=r, column=c * 2 + 1, sticky="e")
                self.stats_cells.append((lab, val))
            for c in (1, 3):
                self.stats_box.columnconfigure(c, weight=1)
        for (lab, val), (label, value, color) in zip(self.stats_cells, rows):
            lab.config(text=label)
            val.config(text=value, fg=color)

    # ======================================================================== défilement et onglets
    def fit(self):
        """Ajuste la zone visible au contenu, sans dépasser la place disponible à l'écran."""
        self.content.update_idletasks()
        cw, ch = self.content.winfo_reqwidth(), self.content.winfo_reqheight()
        avail = self.app.popup_room() - self.head.winfo_reqheight() - round(34 * self.s)
        vh = max(round(220 * self.s), min(ch, avail))
        if self._fit:                   # ne jamais rétrécir : sinon le contenu bouge sous la souris
            cw = max(cw, self._fit[0])
            vh = min(avail, max(vh, self._fit[1]))
        if (cw, vh, ch) != self._fit:
            self._fit = (cw, vh, ch)
            self.canvas.config(width=cw, height=vh, scrollregion=(0, 0, cw, ch))
        self.overflow = max(0, ch - vh)
        self.scroll_target = min(self.scroll_target, self.overflow)
        if self.scroll > self.overflow:
            self.scroll = self.overflow
        self.apply_scroll()

    def apply_scroll(self):
        if not self._fit:
            return
        cw, vh, ch = self._fit
        self.canvas.yview_moveto(self.scroll / ch if ch else 0)
        sb = self.sbar
        sb.delete("all")
        if self.overflow > 0:
            w = int(sb["width"])
            thumb = max(round(24 * self.s), vh * vh / ch)
            y = (vh - thumb) * (self.scroll / self.overflow)
            rrect(sb, 0, y, w, y + thumb, max(2, w // 2), fill="#4a4a5c", outline="")

    def on_wheel(self, delta):
        if self.overflow <= 0:
            return
        start = self.scroll
        self.scroll_target = max(0.0, min(self.overflow, self.scroll_target - delta / 120 * 90 * self.s))
        target = self.scroll_target

        def step(p):
            self.scroll = anim.lerp(start, target, p)
            self.apply_scroll()
        self.app.anim.tween("panel_scroll", 0.22, step, ease=anim.ease_out_cubic)

    def refresh_tabs(self):
        g = self.app.g
        visible = [k for k, _, _ in self.TABS if k not in TAB_UNLOCK or g.feature(TAB_UNLOCK[k])]
        if visible != getattr(self, "_visible_tabs", None):     # un onglet vient d'apparaître
            for lbl in self.tab_lbls.values():
                lbl.pack_forget()
            for k in visible:
                self.tab_lbls[k].pack(side="left", padx=(0, round(12 * self.s)), pady=(0, round(6 * self.s)))
            self._visible_tabs = visible
        ready = {"rebirth": g.stars_gain() >= 1, "transcend": g.relics_gain() >= 1,
                 "ach": self.app.ach_unseen > 0, "cards": g.chests > 0, "chal": bool(g.challenge)}
        for k in self.app.new_tabs:
            ready[k] = True
        for key, text, color in self.TABS:
            self.tab_lbls[key].config(text=text + ("  ✦" if ready[key] and key != self.tab else ""),
                                      fg=color if key == self.tab else MUTED)

    def move_indicator(self, animate=True):
        lbl = self.tab_lbls[self.tab]
        self.head.update_idletasks()
        x, w = lbl.winfo_x(), lbl.winfo_width()
        y = lbl.winfo_y() + lbl.winfo_height() - round(3 * self.s)
        color = {k: c for k, _, c in self.TABS}[self.tab]
        if self.ind is None or not animate or not self.app.anim_on():
            self.indicator.place(x=x, y=y, width=w)
            self.indicator.config(bg=color)
        else:
            x0, w0, c0 = self.ind

            def step(p):
                self.indicator.place(x=anim.lerp(x0, x, p), y=y, width=anim.lerp(w0, w, p))
                self.indicator.config(bg=anim.lerp_color(c0, color, p))
            self.app.anim.tween("tab_indicator", 0.26, step, ease=anim.ease_out_back)
        self.ind = (x, w, color)

    # ======================================================================== actions communes
    def show(self, tab):
        if tab in TAB_UNLOCK and not self.app.g.feature(TAB_UNLOCK[tab]):
            tab = "rebirth"                         # onglet pas encore débloqué
        if tab == self.tab:
            return
        switching = self.tab is not None
        for page in self.pages.values():
            page.pack_forget()
        self.pages[tab].pack(fill="x")
        self.tab = tab
        if tab == "ach":
            self.app.ach_unseen = 0
        self.app.new_tabs.discard(tab)
        self.scroll = self.scroll_target = 0.0
        self.refresh_tabs()
        self.move_indicator(animate=switching)     # avant refresh(), qui sinon le recalerait d'un coup
        self.refresh()
        if switching and self.app.anim_on():       # fondu léger du contenu
            self.app.anim.tween("panel_tab", 0.2, lambda p: self.win.attributes("-alpha", 0.78 + 0.22 * p))

    @staticmethod
    def style(btn, text, enabled, color):
        style_button(btn, text, enabled, color)

    def click(self, kind):
        g = self.app.g
        if (g.stars_gain() if kind == "rebirth" else g.relics_gain()) < 1:
            return
        if kind == "rebirth" and g.feature("biomes"):   # choisir un biome sert de confirmation
            if self.choosing:
                self.close_biome_choice()
            else:
                self.open_biome_choice()
            self.refresh()
            return
        if time.time() < self.confirm[kind]:
            self.confirm[kind] = 0
            if kind == "rebirth":
                self.app.do_rebirth()
            else:
                self.app.do_transcend()
        else:
            self.confirm[kind] = time.time() + 3
        self.refresh()

    def flash_button(self, btn):
        if not self.app.anim_on():
            return
        base = btn.cget("bg")
        self.app.anim.tween(f"btn{id(btn)}", 0.35, lambda p: btn.config(bg=anim.lerp_color("#ffffff", base, p)))

    def buy(self, pid):
        if self.app.g.buy_perk(pid):
            self.app.after_change(rebuild=(pid == "land"))
            self.flash_button(self.rows[pid].btn)
        self.refresh()

    def buy_relic(self, rid):
        if self.app.g.buy_relic(rid):
            self.app.after_change()
            self.flash_button(self.relic_rows[rid].btn)
        self.refresh()

    def refresh(self):
        g = self.app.g
        self.refresh_tabs()
        if self.ind is not None and not self.app.anim.running("tab_indicator"):
            self.move_indicator(animate=False)      # la largeur de l'onglet a pu changer (✦)
        if self.tab == "ach":
            self.app.ach_unseen = 0
        {"rebirth": self.refresh_rebirth, "transcend": self.refresh_transcend,
         "ach": self.refresh_achievements, "cards": self.refresh_cards,
         "chal": self.refresh_challenges}[self.tab](g)
        self.refresh_stats(g)
        self.fit()
        self.app.place_popup(self.win, self.app.star_c)
