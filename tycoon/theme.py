"""Thème : couleurs, typographie et composants réutilisables.

Règle d'or : une couleur = un sens, partout dans le jeu (barre, infobulles, panneau, toasts).

    or      argent                 vert    gain, bonus, possible
    jaune   étoiles                rouge   malus, refus, trop cher
    violet  reliques, évolutions   orange  cartes, coffres
    bleu    information, nouveauté corail  défis

Hiérarchie : titre (gras, clair) > chiffre clé (gros, en couleur) > libellé (petit, gris)
> commandes (petites touches en bas).
"""
import tkinter as tk

from . import anim

# ----- surfaces -----
BG = "#1b1b21"          # barre, fond des fenêtres
BG2 = "#26262e"         # cartes, cases, infobulles
BG3 = "#30303c"         # survol
BORDER = "#3a3a48"
# ----- texte -----
FG = "#ececf2"          # texte principal
MUTED = "#8a8a99"       # libellés
DIM = "#5d5d6e"         # désactivé, indice
# ----- sens -----
GOLD = "#f5c542"        # argent
GREEN = "#4cd27a"       # gain, bonus
RED = "#e05555"         # malus, refus
STAR = "#ffd84a"        # étoiles
VIOLET = "#b48cff"      # reliques, évolutions
ORANGE = "#ffb340"      # cartes, coffres
INFO = "#7fb2ff"        # information, nouveauté
CORAL = "#ff6b6b"       # défis
AMBER = "#e8a33a"       # mitigé (l'un gagne, l'autre perd)
ACCENT = "#3d6df2"      # action neutre

UI = "Segoe UI"
UIB = "Segoe UI Semibold"
EMOJI = "Segoe UI Emoji"


def shade(color, f):
    r, g, b = (int(color[i:i + 2], 16) for i in (1, 3, 5))
    r, g, b = (max(0, min(255, int(c * f))) for c in (r, g, b))
    return f"#{r:02x}{g:02x}{b:02x}"


def tint(color, amount=0.22, base=BG2):
    """Fond sombre teinté d'une couleur (badges, bandeaux)."""
    return anim.lerp_color(base, color, amount)


def rrect(c, x1, y1, x2, y2, r, **kw):
    pts = [x1 + r, y1, x2 - r, y1, x2, y1, x2, y1 + r, x2, y2 - r, x2, y2,
           x2 - r, y2, x1 + r, y2, x1, y2, x1, y2 - r, x1, y1 + r, x1, y1]
    return c.create_polygon(pts, smooth=True, **kw)


class Fonts:
    """Polices à la bonne taille pour l'écran : f(13), f(13, True), f.emoji(16)."""

    def __init__(self, scale):
        self.s = scale

    def __call__(self, px, bold=False):
        return (UIB if bold else UI, -max(1, round(px * self.s)))

    def emoji(self, px):
        return (EMOJI, -max(1, round(px * self.s)))


def style_button(btn, text, enabled, color):
    btn.config(text=text, state="normal" if enabled else "disabled",
               bg=color if enabled else BG3, fg="white", activebackground=shade(color, 1.2),
               activeforeground="white", disabledforeground=DIM)


def section(parent, s, text, top=14):
    """Titre de section : petites capitales grises + filet. Renvoie le label (texte modifiable)."""
    f = Fonts(s)
    row = tk.Frame(parent, bg=parent["bg"])
    row.pack(fill="x", pady=(round(top * s), round(6 * s)))
    lbl = tk.Label(row, text=text.upper(), font=f(10, True), fg=MUTED, bg=parent["bg"])
    lbl.pack(side="left")
    tk.Frame(row, bg=BORDER, height=1).pack(side="left", fill="x", expand=True, padx=(round(8 * s), 0))
    return lbl


class Pill(tk.Label):
    """Petit badge coloré : « Nv 3/10 », « Réussi », « Épique »…"""

    def __init__(self, parent, s, color=MUTED, text=""):
        super().__init__(parent, font=Fonts(s)(10, True), padx=round(6 * s), pady=0)
        self.set(text, color)

    def set(self, text, color=MUTED):
        self.config(text=text, fg=color, bg=tint(color, 0.22))


class Bar:
    """Jauge arrondie (progression)."""

    def __init__(self, parent, s, color, height=6, width=200, track=BORDER):
        self.s = s
        self.color, self.track, self.frac = color, track, 0.0
        self.c = tk.Canvas(parent, height=max(2, round(height * s)), width=round(width * s),
                           bg=parent["bg"], highlightthickness=0, bd=0)
        self.c.bind("<Configure>", lambda e: self.draw())

    def set(self, frac, color=None):
        self.frac = max(0.0, min(1.0, frac))
        if color:
            self.color = color
        self.draw()

    def draw(self):
        c = self.c
        c.delete("all")
        w = c.winfo_width() if c.winfo_width() > 1 else int(c["width"])
        h = int(c["height"])
        r = max(1, h // 2)
        rrect(c, 0, 0, w, h, r, fill=self.track, outline="")
        if self.frac > 0:
            rrect(c, 0, 0, max(h, w * self.frac), h, r, fill=self.color, outline="")


class Kpi:
    """Carte « chiffre clé » : icône + intitulé gris, gros chiffre en couleur, précision en dessous."""

    def __init__(self, parent, s, icon, caption, color):
        f = Fonts(s)
        self.frame = tk.Frame(parent, bg=BG2, padx=round(10 * s), pady=round(7 * s))
        top = tk.Frame(self.frame, bg=BG2)
        top.pack(fill="x")
        self.icon = tk.Label(top, text=icon, font=f.emoji(12), fg=color, bg=BG2)
        self.icon.pack(side="left")
        self.cap = tk.Label(top, text=caption.upper(), font=f(9, True), fg=MUTED, bg=BG2)
        self.cap.pack(side="left", padx=(round(4 * s), 0))
        self.value = tk.Label(self.frame, font=f(19, True), fg=color, bg=BG2, anchor="w")
        self.value.pack(fill="x")
        self.sub = tk.Label(self.frame, font=f(10), fg=MUTED, bg=BG2, anchor="w")
        self.sub.pack(fill="x")

    def set(self, value, sub="", color=None):
        self.value.config(text=value)
        if color:
            self.value.config(fg=color)
        self.sub.config(text=sub)


def kpi_row(parent, s, specs, top=10):
    """Rangée de cartes chiffres clés de même largeur. specs = [(icône, intitulé, couleur), …]."""
    row = tk.Frame(parent, bg=parent["bg"])
    row.pack(fill="x", pady=(round(top * s), 0))
    cards = []
    for k, (icon, cap, color) in enumerate(specs):
        card = Kpi(row, s, icon, cap, color)
        card.frame.grid(row=0, column=k, sticky="nsew", padx=(0 if k == 0 else round(6 * s), 0))
        row.columnconfigure(k, weight=1, uniform="kpi")
        cards.append(card)
    return cards


class Caption:
    """Ligne « libellé gris ……… valeur en couleur », au-dessus d'une jauge par exemple."""

    def __init__(self, parent, s, left="", color=FG):
        f = Fonts(s)
        self.frame = tk.Frame(parent, bg=parent["bg"])
        self.left = tk.Label(self.frame, text=left, font=f(11), fg=MUTED, bg=parent["bg"])
        self.left.pack(side="left")
        self.right = tk.Label(self.frame, font=f(11, True), fg=color, bg=parent["bg"])
        self.right.pack(side="right")

    def set(self, left=None, right="", color=None):
        if left is not None:
            self.left.config(text=left)
        self.right.config(text=right)
        if color:
            self.right.config(fg=color)


# --------------------------------------------------------------------------- infobulle structurée
class RichTip:
    """Affiche une description en éléments hiérarchisés plutôt qu'un bloc de texte.

    spec = liste de tuples :
      ("head", icône, titre, badge|None, couleur_badge)
      ("big", valeur, légende, couleur)            gros chiffre clé
      ("bar", fraction, couleur, libellé, valeur)  jauge + légende
      ("kv", libellé, valeur, couleur)             libellé gris à gauche, valeur colorée à droite
      ("text", texte, couleur)
      ("sep",)
      ("keys", [(touche, action, couleur), …])     commandes en bas, en petites touches
    Si la structure ne change pas, les textes sont mis à jour sur place (pas de clignotement).
    """

    def __init__(self, parent, s):
        self.s, self.f = s, Fonts(s)
        self.frame = tk.Frame(parent, bg=BG2, padx=round(11 * s), pady=round(8 * s))
        self.shape = None
        self.updaters = []

    def render(self, spec):
        if isinstance(spec, str):
            spec = [("text", spec, FG)]
        shape = [(it[0], len(it[1]) if it[0] == "keys" else 0) for it in spec]
        if shape != self.shape:
            for w in self.frame.winfo_children():
                w.destroy()
            self.updaters = [getattr(self, "_" + it[0])() for it in spec]
            self.shape = shape
        for up, it in zip(self.updaters, spec):
            up(*it[1:])

    def _row(self, pady=(0, 0)):
        r = tk.Frame(self.frame, bg=BG2)
        r.pack(fill="x", pady=(round(pady[0] * self.s), round(pady[1] * self.s)))
        return r

    def _head(self):
        f, s = self.f, self.s
        r = self._row((0, 4))
        icon = tk.Label(r, font=f.emoji(15), fg="white", bg=BG2)
        icon.pack(side="left")
        title = tk.Label(r, font=f(14, True), fg=FG, bg=BG2)
        title.pack(side="left", padx=(round(6 * s), 0))
        badge = Pill(r, s)

        def up(ic, text, btext=None, bcolor=MUTED):
            icon.config(text=ic)
            title.config(text=text)
            if btext:
                badge.set(btext, bcolor)
                badge.pack(side="right", padx=(round(12 * s), 0))
            else:
                badge.pack_forget()
        return up

    def _big(self):
        f, s = self.f, self.s
        r = self._row((0, 2))
        val = tk.Label(r, font=f(20, True), bg=BG2)
        val.pack(side="left")
        cap = tk.Label(r, font=f(11), fg=MUTED, bg=BG2)
        cap.pack(side="left", padx=(round(6 * s), 0), pady=(round(6 * s), 0))

        def up(value, caption="", color=FG):
            val.config(text=value, fg=color)
            cap.config(text=caption)
        return up

    def _bar(self):
        s = self.s
        r = self._row((4, 2))
        cap = Caption(r, s)
        cap.frame.pack(fill="x")
        bar = Bar(r, s, GOLD, height=5, width=230)
        bar.c.pack(fill="x", pady=(round(3 * s), 0))

        def up(frac, color, left="", right=""):
            cap.set(left, right, color)
            bar.set(frac, color)
        return up

    def _kv(self):
        f, s = self.f, self.s
        r = self._row((1, 1))
        lab = tk.Label(r, font=f(11), fg=MUTED, bg=BG2)
        lab.pack(side="left")
        val = tk.Label(r, font=f(12, True), bg=BG2)
        val.pack(side="right", padx=(round(16 * s), 0))

        def up(label, value, color=FG):
            lab.config(text=label)
            val.config(text=value, fg=color)
        return up

    def _text(self):
        lbl = tk.Label(self.frame, font=self.f(11), bg=BG2, justify="left", anchor="w",
                       wraplength=round(300 * self.s))
        lbl.pack(fill="x", pady=(round(1 * self.s), round(1 * self.s)))

        def up(text, color=MUTED):
            lbl.config(text=text, fg=color)
        return up

    def _sep(self):
        tk.Frame(self.frame, bg=BORDER, height=1).pack(fill="x", pady=(round(6 * self.s), round(5 * self.s)))
        return lambda: None

    def _keys(self):
        f, s = self.f, self.s
        grid = tk.Frame(self.frame, bg=BG2)
        grid.pack(fill="x")
        cells = []

        def up(keys):
            if not cells:
                for r in range(len(keys)):
                    k = tk.Label(grid, font=f(9, True), fg=FG, bg=BORDER, padx=round(5 * s))
                    k.grid(row=r, column=0, sticky="w", pady=round(1 * s))
                    a = tk.Label(grid, font=f(11), bg=BG2, anchor="w")
                    a.grid(row=r, column=1, sticky="w", padx=(round(7 * s), 0))
                    cells.append((k, a))
            for (k, a), item in zip(cells, keys):
                key, action = item[0], item[1]
                color = item[2] if len(item) > 2 else MUTED
                k.config(text=key)
                a.config(text=action, fg=color)
        return up
