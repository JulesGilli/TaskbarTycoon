"""Menu « Construire » d'une case vide : un tableau lisible plutôt qu'une liste de texte.

Une ligne par bâtiment : icône et nom | gain ici, le chiffre clé (vert, ou rouge s'il fait perdre) |
effets de voisinage en pastilles | prix (or si abordable, rouge sinon). Le meilleur gain abordable est
signalé. La fenêtre se met à jour en direct et se ferme au clic dehors, avec Échap ou en changeant d'appli.
"""
import tkinter as tk

from .content import BUILDINGS, TRANSCEND_MIN
from .theme import BG2, BG3, BORDER, DIM, FG, GOLD, GREEN, INFO, MUTED, RED, VIOLET, Fonts, Pill, shade
from .util import fmt


def build_options(g, i):
    """Ce que la case vide i peut accueillir, dans l'ordre des bâtiments."""
    opts = []
    mystery = teased = False
    can_transcend = g.transcendences > 0 or g.transcend_stars() >= TRANSCEND_MIN
    for b in BUILDINGS:
        if not g.building_unlocked(b["id"]):
            if can_transcend and not teased:        # aperçu du prochain bâtiment cosmique
                teased = True
                opts.append({"kind": "teaser", "b": b})
            continue
        if g.in_challenge("monoculture") and any(s and s["b"] != b["id"] for s in g.slots):
            continue                                # défi : un seul type de bâtiment
        cost = g.build_cost(b["id"])
        if g.money < cost and b["cost"] > max(g.money, g.run_earned, 10) * 50:
            if not mystery:                         # encore loin : un seul « ??? » garde la surprise
                mystery = True
                opts.append({"kind": "mystery", "b": b, "cost": cost})
            continue
        opts.append({"kind": "build", "b": b, "cost": cost, "pv": g.placement_preview(i, b["id"])})
    return opts


def signed(v, unit=""):
    return f"+{fmt(v)}{unit}" if v >= 0 else f"−{fmt(-v)}{unit}"


class BuildPicker:
    def __init__(self, app, i):
        self.app, self.i = app, i
        s = self.s = app.scale
        self.f = Fonts(s)
        t = self.win = tk.Toplevel(app.root)
        t.overrideredirect(True)
        t.attributes("-topmost", True)
        t.configure(bg=BORDER)
        t._lock = True
        self.body = tk.Frame(t, bg=BG2, padx=round(10 * s), pady=round(8 * s))
        self.body.pack(padx=1, pady=1)
        self.shape = None
        self.rows = []
        self.opts = []
        self.minw = [0] * 5             # largeur mini des colonnes, qui ne fait que grandir
        self.had_focus = False
        self.refresh()
        t.bind("<ButtonPress>", self.on_press)
        t.bind("<Escape>", lambda e: app.close_picker())
        t.bind("<FocusIn>", lambda e: setattr(self, "had_focus", True))
        t.bind("<FocusOut>", lambda e: t.after(150, self.check_focus))

    # ----- construction -----
    def neighbours_text(self):
        g, i = self.app.g, self.i
        names = [f"{g.form(g.slots[j])['icon']} {g.form(g.slots[j])['name']}"
                 for j in (i - 1, i + 1) if 0 <= j < len(g.slots) and g.slots[j]]
        if not names:
            return "Aucun voisin pour l'instant"
        return "À côté de " + names[0] if len(names) == 1 else f"Entre {names[0]} et {names[1]}"

    def _build(self):
        s, f = self.s, self.f
        for w in self.body.winfo_children():
            w.destroy()
        tk.Label(self.body, text="Construire ici", font=f(13, True), fg=FG, bg=BG2, anchor="w").pack(fill="x")
        self.sub = tk.Label(self.body, font=f(10), fg=MUTED, bg=BG2, anchor="w", justify="left")
        self.sub.pack(fill="x", pady=(0, round(6 * s)))
        grid = self.grid = tk.Frame(self.body, bg=BG2)
        grid.pack(fill="x")
        grid.columnconfigure(3, weight=1)
        for c, w in enumerate(self.minw):
            grid.columnconfigure(c, minsize=w)
        for c, (text, anchor) in enumerate((("Bâtiment", "w"), ("Gain/s", "e"), ("Voisinage", "w"), ("Prix", "e"))):
            tk.Label(grid, text=text.upper(), font=f(9, True), fg=DIM, bg=BG2, anchor=anchor,
                     padx=round(6 * s)).grid(row=0, column=c + 1 if c else 0, columnspan=1 if c else 2,
                                             sticky="ew", pady=(0, round(2 * s)))
        tk.Frame(grid, bg=BORDER, height=1).grid(row=1, column=0, columnspan=5, sticky="ew", pady=(0, round(2 * s)))
        self.rows = []
        pad = round(4 * s)
        for k, o in enumerate(self.opts):
            r = k + 2
            row = {"icon": tk.Label(grid, font=f.emoji(15), fg=FG, bg=BG2, padx=round(5 * s), pady=pad),
                   "name": tk.Label(grid, font=f(12, True), bg=BG2, anchor="w", padx=round(2 * s)),
                   "delta": tk.Label(grid, font=f(12, True), bg=BG2, anchor="e", padx=round(10 * s)),
                   "tags": tk.Frame(grid, bg=BG2, padx=round(4 * s)),
                   "cost": tk.Label(grid, font=f(12, True), bg=BG2, anchor="e", padx=round(6 * s)),
                   "tagkey": None}
            for c, key in enumerate(("icon", "name", "delta", "tags", "cost")):
                row[key].grid(row=r, column=c, sticky="nsew")
                self._bind(row[key], k)
            self.rows.append(row)
        if not self.opts:
            tk.Label(grid, text="Rien à construire ici pour l'instant.", font=f(11), fg=MUTED, bg=BG2) \
                .grid(row=2, column=0, columnspan=5, sticky="w", pady=round(6 * s))
        foot = tk.Frame(self.body, bg=BG2)
        foot.pack(fill="x", pady=(round(6 * s), 0))
        tk.Frame(foot, bg=BORDER, height=1).pack(fill="x", pady=(0, round(5 * s)))
        if self.app.g.feature("guide"):
            guide = tk.Label(foot, text="📖  Guide des voisins", font=f(11, True), fg=INFO, bg=BG2, cursor="hand2")
            guide.pack(side="left")
            guide.bind("<Button-1>", lambda e: (self.app.close_picker(), self.app.show_guide()))
            guide.bind("<Enter>", lambda e: guide.config(fg=FG))
            guide.bind("<Leave>", lambda e: guide.config(fg=INFO))
        tk.Label(foot, text="Échap pour fermer", font=f(10), fg=DIM, bg=BG2).pack(side="right")

    def _bind(self, w, k):
        w.bind("<Enter>", lambda e: self.hover(k, True))
        w.bind("<Leave>", lambda e: self.hover(k, False))
        w.bind("<Button-1>", lambda e: self.click(k))

    # ----- mise à jour en direct -----
    def refresh(self):
        g = self.app.g
        if self.i >= len(g.slots) or g.slots[self.i] is not None:     # case prise entre-temps
            self.app.close_picker()
            return
        self.opts = build_options(g, self.i)
        shape = tuple((o["kind"], o["b"]["id"]) for o in self.opts) + (g.feature("guide"),)
        if shape != self.shape:
            self.shape = shape
            self._build()
        self.sub.config(text=self.neighbours_text() + " · le gain compte aussi l'effet sur les voisins")
        buildable = [o for o in self.opts if o["kind"] == "build" and g.money >= o["cost"] and o["pv"]["delta"] > 0]
        best = max(buildable, key=lambda o: o["pv"]["delta"]) if len(buildable) > 1 else None
        for row, o in zip(self.rows, self.opts):
            self._update_row(row, o, o is best)
        self._ratchet()

    def _update_row(self, row, o, best):
        g, b = self.app.g, o["b"]
        tags = []
        if o["kind"] == "teaser":
            n = b["transcend"]
            row["icon"].config(text="🔒")
            row["name"].config(text=f"{b['icon']} {b['name']}", fg=VIOLET)
            row["delta"].config(text="")
            tags.append((f"après {n} transcendance{'s' if n > 1 else ''}", VIOLET))
            row["cost"].config(text="")
            row["ok"] = False
        elif o["kind"] == "mystery":
            row["icon"].config(text="🔒")
            row["name"].config(text="???", fg=DIM)
            row["delta"].config(text="")
            tags.append(("à découvrir", DIM))
            row["cost"].config(text=fmt(o["cost"]), fg=DIM)
            row["ok"] = False
        else:
            ok = row["ok"] = g.money >= o["cost"]
            pv = o["pv"]
            row["icon"].config(text=b["icon"])
            row["name"].config(text=b["name"], fg=FG if ok else MUTED)
            d = pv["delta"]
            color = GREEN if d > 0 else (RED if d < 0 else MUTED)
            row["delta"].config(text=signed(d, "/s"), fg=color if ok else shade(color, 0.62))
            own = pv["own_pct"]
            if abs(own) > 1e-9:
                tags.append((f"{'▲' if own > 0 else '▼'} {own * 100:+.0f} % ici".replace("-", "−"),
                             GREEN if own > 0 else RED))
            if pv["neighbors_delta"] < -1e-9:
                tags.append(("⚠ gêne ses voisins", RED))
            elif pv["neighbors_delta"] > 1e-9:
                tags.append(("✚ aide ses voisins", GREEN))
            if best:
                tags.append(("★ meilleur gain", GOLD))
            row["cost"].config(text=fmt(o["cost"]), fg=GOLD if ok else RED)
        cursor = "hand2" if row["ok"] else ""
        key = tuple(tags)
        if key != row["tagkey"]:                # pastilles refaites seulement si elles changent
            row["tagkey"] = key
            for w in row["tags"].winfo_children():
                w.destroy()
            k = self.rows.index(row)
            for text, color in tags:
                pill = Pill(row["tags"], self.s, color, text)
                pill.pack(side="left", padx=(0, round(4 * self.s)))
                self._bind(pill, k)
        for key_ in ("icon", "name", "delta", "tags", "cost"):
            row[key_].config(cursor=cursor)
        for pill in row["tags"].winfo_children():
            pill.config(cursor=cursor)

    def _ratchet(self):
        """Les colonnes ne rétrécissent jamais : rien ne bouge sous la souris quand l'argent change."""
        self.grid.update_idletasks()
        for c in range(5):
            bbox = self.grid.grid_bbox(c, 2, c, len(self.rows) + 1)
            if bbox and bbox[2] > self.minw[c]:
                self.minw[c] = bbox[2]
                self.grid.columnconfigure(c, minsize=bbox[2])

    # ----- souris et clavier -----
    def hover(self, k, on):
        row = self.rows[k]
        bg = BG3 if on and row.get("ok") else BG2
        for key in ("icon", "name", "delta", "tags", "cost"):
            row[key].config(bg=bg)

    def click(self, k):
        o, row = self.opts[k], self.rows[k]
        if o["kind"] != "build":
            return "break"
        if not row.get("ok"):                   # pas assez d'argent : le prix clignote
            row["cost"].config(fg="white")
            self.win.after(120, lambda: row["cost"].winfo_exists() and row["cost"].config(fg=RED))
            return "break"
        self.app.close_picker()
        self.app.do_build(self.i, o["b"]["id"])
        return "break"

    def on_press(self, e):
        w = self.win
        x, y = e.x_root, e.y_root
        if not (w.winfo_rootx() <= x < w.winfo_rootx() + w.winfo_width()
                and w.winfo_rooty() <= y < w.winfo_rooty() + w.winfo_height()):
            self.app.close_picker()             # clic à côté : on ferme, comme un menu
            return "break"

    def grab(self):
        try:
            self.win.focus_force()
            self.win.grab_set()
        except tk.TclError:
            pass

    def check_focus(self):
        if self.app.picker is not self or not self.win.winfo_exists():
            return
        try:
            focused = self.win.focus_get()
        except (KeyError, tk.TclError):
            focused = None
        if focused is None and self.had_focus:  # l'utilisateur est passé à une autre fenêtre
            self.app.close_picker()
