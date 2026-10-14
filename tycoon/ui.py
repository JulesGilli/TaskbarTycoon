"""Interface Tkinter : la barre, les infobulles, les menus et les notifications.
Le panneau ⭐ est dans panel.py, les couleurs et composants dans theme.py."""
import math
import os
import subprocess
import sys
import time
import tkinter as tk
from tkinter import messagebox

from . import anim
from . import save as savefile
from .winapi import (foreground_is_fullscreen, set_topmost, single_instance, taskbar_rect,
                     virtual_screen)
from .achievements import ACH_BONUS, AMAP
from .cards import CHESTS_PER_TRANSCEND, CMAP
from .challenges import CHMAP
from .content import (ACCOUNTANT_RATIOS, BIOME_MAP, BMAP, BUILDINGS, COIN_LIFETIME, EVOLUTIONS,
                      EVOLVE_LEVEL, FORMS, FRENZY_MULT, PERKS, RELIC_BONUS, STAR_UNIT, TIER_INCOME)
from .game import Game
from .panel import RebirthPanel
from .picker import BuildPicker
from .theme import (ACCENT, AMBER, BG, BG2, BG3, BORDER, CORAL, DIM, EMOJI, FG, GOLD, GREEN, INFO, MUTED,
                    ORANGE, RED, STAR, UI, UIB, VIOLET, Fonts, Pill, RichTip, rrect, shade)
from .unlocks import FMAP, HINTS, HMAP, TAB_UNLOCK
from .util import fmt, fmt_mult, fmt_time

ROOT_DIR = os.path.dirname(os.path.dirname(os.path.abspath(__file__)))
LAUNCHER = os.path.join(ROOT_DIR, "taskbar_tycoon.pyw")
STARTUP_LNK = os.path.join(os.environ.get("APPDATA", ""), "Microsoft", "Windows", "Start Menu",
                           "Programs", "Startup", "Taskbar Tycoon.lnk")


class App:
    def __init__(self):
        self.g = Game()
        self.ach_pending = []           # succès débloqués pas encore annoncés
        self.ach_unseen = 0             # pastille ✦ sur l'onglet Succès
        self.ach_announce_at = time.time() + 1.5   # laisse passer le toast hors-ligne d'abord
        self.g.on("achievement", self.on_achievement)
        self.g.on("unlock", self.on_unlock)
        self.unlock_pending = []        # fonctionnalités débloquées pas encore annoncées
        self.new_tabs = set()           # onglets apparus et pas encore visités (✦)
        self.hint_win = None            # bulle du tutoriel
        self.hint_id = None
        self.hint_seen = {}             # secondes d'affichage par bulle
        self.g.on("coin", self.on_coin)
        self.g.on("coin_spawn", lambda g, i: self.refresh_ui())
        self.g.on("coin_missed", lambda g, i: self.refresh_ui())
        self.g.on("auto_rebirth", self.on_auto_rebirth)
        self.g.on("challenge_start", self.on_challenge_start)
        self.g.on("challenge_done", self.on_challenge_done)
        self.g.on("challenge_failed", self.on_challenge_failed)
        # chaque construction / amélioration / évolution s'anime, même faite par un automate
        self.g.on("build", lambda g, i, **d: self.pop(i, "build"))
        self.g.on("upgrade", lambda g, i, **d: self.pop(i, "bump"))
        self.g.on("evolve", lambda g, i, **d: (self.pop(i, "evolve"), self.burst(i, VIOLET)))
        self.g.on("coin_spawn", lambda g, i: self.coin_appears())
        self.saved_pos = None
        self.settings = {"anim": True}
        last_seen = self.load()

        self.root = root = tk.Tk()
        root.withdraw()
        root.title("Taskbar Tycoon")
        root.overrideredirect(True)
        root.attributes("-topmost", True)
        root.configure(bg=BORDER)
        root.report_callback_exception = self.on_error
        self.scale = root.winfo_fpixels("1i") / 96.0

        self.menu_open = False
        self.hidden = False
        self.hover = None
        self.flash = {}
        self.tip = None
        self.tip_src = None
        self.tip_widget = None
        self.panel = None
        self.picker = None
        self.guide = None
        self.toast_win = None
        self.toast_queue = []
        self.drag = None
        self.slot_canvases = []
        # animation
        self.anim = anim.Animator()
        self.anim.enabled = self.settings.get("anim", True)
        self.fx = {}                    # effets par case : échelle, décalage, survol, éclat, onde
        self.dirty = set()              # éléments à redessiner à la prochaine image
        self.glowing = []               # cases dont l'évolution est payable (lueur violette)
        self.shown_money = None         # argent affiché (rattrape la vraie valeur en douceur)
        self.shown_progress = 0.0
        self.coin_in = 1.0              # apparition de la pièce dorée (0 -> 1)
        self.floats = []                # petites fenêtres « +X » qui s'envolent
        self._last_frame = time.perf_counter()
        self._last_backup = time.time()

        self.compute_metrics()
        self.build_ui()
        root.deiconify()
        self.place_window(self.saved_pos)

        if last_seen:
            gain, t = self.g.offline(time.time() - last_seen)
            if gain >= 1 and t >= 60:
                self.root.after(600, lambda: self.toast(
                    f"💤  Bon retour : +{fmt(gain)}\nTes bâtiments ont produit pendant ton absence ({fmt_time(t)}).",
                    7000, GOLD))
        self.g.check_achievements()     # rattrape les succès déjà mérités (anciennes sauvegardes)

        self.t_last = time.time()
        self.tick()
        self.refresh_loop()
        self.watch_loop()
        self.autosave_loop()
        self.entrance()
        self.frame_loop()
        self.root.after(1500, self.hint_loop)

    # ----- animation -----
    def anim_on(self):
        return self.settings.get("anim", True)

    def glow(self, period, phase=0.0):
        """Lueur qui respire (0 -> 1), figée à mi-hauteur si les animations sont coupées."""
        return anim.wave(period, phase=phase) if self.anim_on() else 0.6

    def fx_of(self, i):
        return self.fx.setdefault(i, {"scale": 1.0, "dx": 0.0, "hover": 0.0, "flash": 0.0, "burst": None})

    def mark(self, key):
        self.dirty.add(key)

    def tile_tween(self, i, name, duration, fn, ease=anim.ease_out_cubic, delay=0.0):
        def step(p):
            fn(self.fx_of(i), p)
            self.mark(i)
        self.anim.tween(f"{name}{i}", duration, step, ease=ease, delay=delay)

    def pop(self, i, kind="bump", delay=0.0):
        """Petit rebond d'une tuile : bump (amélioration), build, evolve, in (apparition en cascade)."""
        start, dur = {"bump": (1.13, 0.26), "build": (0.55, 0.38), "evolve": (0.35, 0.6),
                      "in": (0.0, 0.42)}[kind]
        fx = self.fx_of(i)
        fx["scale"] = start
        ease = anim.ease_out_cubic if kind == "bump" else anim.ease_out_back
        self.tile_tween(i, "pop", dur, lambda f, p: f.__setitem__("scale", anim.lerp(start, 1.0, p)),
                        ease=ease, delay=delay)
        if kind in ("build", "evolve"):
            fx["flash"] = 1.0
            self.tile_tween(i, "flash", 0.45, lambda f, p: f.__setitem__("flash", 1 - p), delay=delay)
        self.mark(i)

    def shake(self, i):
        """Refus (pas assez d'argent) : la tuile tremble."""
        amp = self.S * 0.12
        self.tile_tween(i, "shake", 0.3,
                        lambda f, p: f.__setitem__("dx", math.sin(p * math.pi * 6) * (1 - p) * amp),
                        ease=anim.linear)

    def burst(self, i, color):
        """Onde qui part de la tuile (pièce ramassée, évolution...)."""
        def fn(f, p):
            f["burst"] = (p, color) if p < 1 else None
        self.tile_tween(i, "burst", 0.5, fn, ease=anim.ease_out_cubic)

    def cascade_in(self):
        """Après une renaissance : les cases apparaissent l'une après l'autre."""
        for i in range(len(self.slot_canvases)):
            self.pop(i, "in", delay=0.035 * i)

    def coin_appears(self):
        self.coin_in = 0.0
        self.anim.tween("coin_in", 0.4, lambda p: setattr(self, "coin_in", p), ease=anim.ease_out_back)
        self.refresh_ui()

    def float_text(self, text, color=GOLD, anchor=None, big=False):
        """« +X » qui s'envole au-dessus de la barre (ou en dessous si elle est en haut de l'écran)."""
        if not self.anim_on() or self.hidden:
            return
        while len(self.floats) >= 6:
            old = self.floats.pop(0)
            try:
                old.destroy()
            except tk.TclError:
                pass
        s = self.scale
        t = tk.Toplevel(self.root)
        t.overrideredirect(True)
        t.attributes("-topmost", True)
        t.configure(bg=shade(color, 0.6))
        tk.Label(t, text=text, fg=color, bg=BG2, font=(UIB, -round((17 if big else 13) * s)),
                 padx=round(7 * s), pady=round(1 * s)).pack(padx=1, pady=1)
        t.update_idletasks()
        w, h = t.winfo_reqwidth(), t.winfo_reqheight()
        anchor = anchor or self.money_lbl
        x = anchor.winfo_rootx() + anchor.winfo_width() // 2 - w // 2
        ry = self.root.winfo_rooty()
        above = ry > self.root.winfo_screenheight() // 2
        y0 = ry - h - 4 if above else ry + self.root.winfo_height() + 4
        rise = round(34 * s) * (-1 if above else 1)
        t.attributes("-alpha", 0.0)
        t.geometry(f"+{x}+{y0}")
        self.floats.append(t)

        def step(p):
            t.geometry(f"+{x}+{int(y0 + rise * p)}")
            t.attributes("-alpha", min(1.0, p / 0.12) * (1 - max(0.0, (p - 0.55) / 0.45)))

        def done():
            if t in self.floats:
                self.floats.remove(t)
            t.destroy()
        self.anim.tween(f"float{id(t)}", 1.0, step, ease=anim.ease_out_cubic, on_done=done)

    def fade_in(self, win, dy=14, duration=0.22):
        """Apparition d'une fenêtre : glisse de dy pixels vers sa place en devenant opaque."""
        dy = round(dy * self.scale)
        win._dy = dy

        def step(p):
            win._dy = dy * (1 - p)
            win.attributes("-alpha", p)
            if getattr(win, "_anchor", None) is not None:
                self.place_popup(win, win._anchor)
            elif win is self.hint_win:
                self.place_hint()
        win.attributes("-alpha", 0.0 if self.anim_on() else 1.0)
        self.anim.tween(f"fade{id(win)}", duration, step, ease=anim.ease_out_cubic)

    def fade_out(self, win, dy=10, duration=0.16):
        """Disparition puis destruction de la fenêtre."""
        dy = round(dy * self.scale)

        def step(p):
            win._dy = dy * p
            win.attributes("-alpha", 1 - p)
            if getattr(win, "_anchor", None) is not None:
                self.place_popup(win, win._anchor)
        self.anim.tween(f"fade{id(win)}", duration, step, ease=anim.ease_in_out_cubic,
                        on_done=lambda: win.destroy())

    def entrance(self):
        """Au lancement, la barre monte depuis la barre des tâches en apparaissant."""
        x, y = self.saved_pos
        drop = round(self.H * 0.8)
        self.root.attributes("-alpha", 0.0 if self.anim_on() else 1.0)

        def step(p):
            self.root.geometry(f"+{x}+{int(y + drop * (1 - p))}")
            self.root.attributes("-alpha", p)
        self.anim.tween("entrance", 0.5, step, ease=anim.ease_out_cubic, delay=0.05)

    def frame_loop(self):
        """Boucle d'images : animations, argent qui défile, lueurs. 60 i/s quand ça bouge, sinon 30."""
        now = time.perf_counter()
        dt = min(0.2, now - self._last_frame)
        self._last_frame = now
        try:
            self.anim.tick(now)
            if not self.hidden:
                self.update_money_display(dt)
                keys = set(self.dirty)
                self.dirty.clear()
                g = self.g
                if self.anim_on():
                    if g.coin:
                        keys.add(g.coin["slot"])
                    keys.update(self.glowing)
                    if g.stars_gain() >= 1 or g.relics_gain() >= 1:
                        keys.add("star")
                    if g.chests:
                        keys.add("chest")
                if self.hint_win and not self.anim.running(f"fade{id(self.hint_win)}"):
                    self.place_hint()
                for k in keys:
                    if isinstance(k, int):
                        if k < len(self.slot_canvases) and k < len(g.slots):
                            self.draw_slot(k)
                    elif k == "star":
                        self.draw_star()
                    elif k == "chest":
                        self.draw_chest()
                    elif k == "plus":
                        self.draw_plus()
        except Exception:
            self.on_error(*sys.exc_info())
        self.root.after(16 if (self.anim.active() or self.dirty) else 33, self.frame_loop)

    def update_money_display(self, dt):
        """L'argent affiché rattrape le vrai montant (en échelle log : ça marche de 10 à 1e30)."""
        g = self.g
        target = max(0.0, g.money)
        shown = self.shown_money
        if shown is None or not self.anim_on() or shown <= 0 or target <= 0:
            shown = target
        else:
            ls, lt = math.log10(shown + 1), math.log10(target + 1)
            ls = anim.smooth_towards(ls, lt, dt, speed=12.0)
            shown = target if abs(ls - lt) < 1e-4 else 10 ** ls - 1
        self.shown_money = shown
        text = fmt(shown)
        if self.money_lbl.cget("text") != text:
            self.money_lbl.config(text=text)
        # barre de progression : prochaine étoile, ou objectif du défi
        prog = self.progress_value()
        if prog < self.shown_progress - 0.3:     # étoile gagnée : la barre repart de zéro
            self.shown_progress = prog
        self.shown_progress = (anim.smooth_towards(self.shown_progress, prog, dt, speed=8.0)
                               if self.anim_on() else prog)
        self.draw_progress()

    def progress_value(self):
        g = self.g
        if g.challenge:
            target = CHMAP[g.challenge["id"]]["target"]
            return min(1.0, math.log10(1 + max(0.0, g.run_earned)) / math.log10(1 + target))
        raw = math.sqrt(max(0.0, g.run_earned) / STAR_UNIT) * g.star_gain_mult()
        return raw - math.floor(raw)

    def draw_progress(self):
        c = self.prog_c
        w = c.winfo_width()
        if w <= 1:
            return
        c.delete("all")
        h = c.winfo_height()
        color = CORAL if self.g.challenge else STAR
        c.create_rectangle(0, 0, w, h, fill=BG3, outline="")
        c.create_rectangle(0, 0, max(0, w * self.shown_progress), h, fill=color, outline="")

    # ----- tutoriel -----
    def hint_loop(self):
        try:
            self.update_hint()
        except Exception:
            self.on_error(*sys.exc_info())
        self.root.after(1000, self.hint_loop)

    def current_hint(self):
        g = self.g
        if not g.PROGRESSIVE or "skip" in g.hints_done:
            return None
        for h in HINTS:
            if h["id"] in g.hints_done:
                continue
            try:
                done = h["done"](g)
            except Exception:
                done = False
            if done or (h.get("timeout") and self.hint_seen.get(h["id"], 0) >= h["timeout"]):
                g.hints_done.append(h["id"])
                continue
            try:
                if h["show"](g):
                    return h
            except Exception:
                pass
        return None

    def update_hint(self):
        h = self.current_hint()
        if h and (self.panel or self.hidden or self.menu_open or self.guide):
            h = None                        # on ne parle pas par-dessus un panneau ouvert
        if h:
            self.hint_seen[h["id"]] = self.hint_seen.get(h["id"], 0) + 1
        if not h:
            if self.hint_win:
                win, self.hint_win, self.hint_id = self.hint_win, None, None
                self.fade_out(win, dy=8, duration=0.2)
            return
        if self.hint_id != h["id"]:
            if self.hint_win:
                self.hint_win.destroy()
            self.hint_win = self.make_hint(h)
            self.hint_id = h["id"]
            self.place_hint()
            self.fade_in(self.hint_win, dy=10, duration=0.3)
        else:
            self.place_hint()

    def make_hint(self, h):
        s = self.scale
        t = tk.Toplevel(self.root)
        t.overrideredirect(True)
        t.attributes("-topmost", True)
        t.configure(bg=ACCENT)
        box = tk.Frame(t, bg=BG2)
        box.pack(padx=2, pady=2)
        row = tk.Frame(box, bg=BG2)
        row.pack(fill="x")
        tk.Label(row, text=h["text"], bg=BG2, fg=FG, font=(UIB, -round(13 * s)), justify="left",
                 padx=round(10 * s), pady=round(6 * s)).pack(side="left")
        close = tk.Label(row, text="✕", bg=BG2, fg=MUTED, font=(UI, -round(13 * s)), cursor="hand2",
                         padx=round(8 * s))
        close.pack(side="right", fill="y")
        close.bind("<Button-1>", lambda e, hid=h["id"]: self.dismiss_hint(hid))
        skip = tk.Label(box, text="Passer le tutoriel", bg=BG2, fg=DIM, font=(UI, -round(10 * s)),
                        cursor="hand2", padx=round(10 * s))
        skip.pack(anchor="e", pady=(0, round(3 * s)))
        skip.bind("<Button-1>", lambda e: self.dismiss_hint("skip"))
        return t

    def dismiss_hint(self, hid):
        if hid not in self.g.hints_done:
            self.g.hints_done.append(hid)
        self.update_hint()
        self.save()

    def hint_anchor(self):
        g = self.g
        kind = HMAP[self.hint_id]["anchor"] if self.hint_id in HMAP else "money"
        tiles = self.slot_canvases
        if kind == "empty":
            return next((tiles[i] for i, sl in enumerate(g.slots) if sl is None and i < len(tiles)), self.slots_frame)
        if kind == "building":
            return next((tiles[i] for i, sl in enumerate(g.slots) if sl and i < len(tiles)), self.slots_frame)
        if kind == "plus":
            return self.plus_c if self.plus_c.winfo_ismapped() else self.slots_frame
        if kind == "star":
            return self.star_c
        return self.money_lbl

    def place_hint(self):
        """Au-dessus de l'élément concerné, en flottant doucement ; au-dessus du toast s'il y en a un."""
        t = self.hint_win
        if not t:
            return
        a = self.hint_anchor()
        t.update_idletasks()
        w, h = t.winfo_reqwidth(), t.winfo_reqheight()
        sw, sh = self.root.winfo_screenwidth(), self.root.winfo_screenheight()
        x = min(max(0, a.winfo_rootx() + a.winfo_width() // 2 - w // 2), max(0, sw - w))
        ry = self.root.winfo_rooty()
        above = ry > sh // 2
        gap = round(8 * self.scale)
        if self.toast_win:
            gap += self.toast_win.winfo_height() + round(6 * self.scale)
        bob = anim.wave(2.4) * 3 * self.scale if self.anim_on() else 0
        dy = getattr(t, "_dy", 0)
        y = ry - h - gap - bob + dy if above else ry + self.root.winfo_height() + gap + bob - dy
        t.geometry(f"+{int(x)}+{int(y)}")

    # ----- géométrie -----
    def compute_metrics(self):
        s = self.scale
        tb = self.tb = taskbar_rect()
        if tb and (tb[2] - tb[0]) > (tb[3] - tb[1]):
            h = tb[3] - tb[1]
        else:
            h = round(48 * s)
        self.H = max(round(36 * s), min(h, round(72 * s)))
        self.Hi = self.H - 2                       # hauteur intérieure (bordure 1 px)
        self.pad = max(3, round(self.Hi * 0.11))
        self.S = self.Hi - 2 * self.pad            # taille d'une tuile
        self.gap = max(3, round(self.Hi * 0.10))

    def default_pos(self):
        sh = self.root.winfo_screenheight()
        if self.tb and (self.tb[2] - self.tb[0]) > (self.tb[3] - self.tb[1]):
            bottom = min(self.tb[3], sh) if self.tb[3] > sh // 2 else self.tb[1] + self.H
            return self.tb[0] + round(12 * self.scale), bottom - self.H
        return round(12 * self.scale), sh - self.H - round(60 * self.scale)

    def place_window(self, pos=None):
        # bureau virtuel (tous les écrans)
        ox, oy, vw, vh = virtual_screen()
        vw = vw or self.root.winfo_screenwidth()
        vh = vh or self.root.winfo_screenheight()
        if not (pos and ox - 50 <= pos[0] < ox + vw - 50 and oy <= pos[1] < oy + vh - 10):
            pos = self.default_pos()
        self.root.geometry(f"+{int(pos[0])}+{int(pos[1])}")
        self.saved_pos = (int(pos[0]), int(pos[1]))

    def popup_room(self):
        """Hauteur disponible pour une fenêtre au-dessus (ou en dessous) de la barre."""
        ry, sh = self.root.winfo_rooty(), self.root.winfo_screenheight()
        return ry - 14 if ry > sh // 2 else sh - ry - self.root.winfo_height() - 14

    def place_popup(self, win, anchor_widget):
        win._anchor = anchor_widget
        dy = getattr(win, "_dy", 0)
        win.update_idletasks()
        w, h = win.winfo_reqwidth(), win.winfo_reqheight()
        ax = anchor_widget.winfo_rootx() + anchor_widget.winfo_width() // 2
        ry = self.root.winfo_rooty()
        sw = self.root.winfo_screenwidth()
        x = min(max(0, ax - w // 2), max(0, sw - w))
        if getattr(win, "_lock_x", None) is not None:      # fenêtre « posée » : on ne la recentre plus
            x = min(max(0, win._lock_x), max(0, sw - w))
        elif getattr(win, "_lock", False):
            win._lock_x = x
        sh = self.root.winfo_screenheight()
        if ry > sh // 2:            # barre en bas : au-dessus, quitte à toucher le haut de l'écran
            y = max(0, ry - h - 6) + dy
        else:                       # barre en haut : en dessous
            y = ry + self.root.winfo_height() + 6 - dy
        win.geometry(f"+{x}+{int(y)}")

    # ----- construction de la barre -----
    def build_ui(self):
        root, s, Hi = self.root, self.scale, self.Hi
        self.bar = bar = tk.Frame(root, bg=BG)
        bar.pack(padx=1, pady=1)

        # poignée
        gw = round(14 * s)
        self.grip = g = tk.Canvas(bar, width=gw, height=Hi, bg=BG, highlightthickness=0, cursor="fleur")
        g.pack(side="left")
        d = max(2, round(2 * s))
        for row in range(3):
            for col in range(2):
                cx = gw // 2 + (col * 2 - 1) * round(2.5 * s)
                cy = Hi // 2 + (row - 1) * round(5 * s)
                g.create_oval(cx - d / 2, cy - d / 2, cx + d / 2, cy + d / 2, fill=MUTED, outline="")
        g.bind("<ButtonPress-1>", self.drag_start)
        g.bind("<B1-Motion>", self.drag_move)
        g.bind("<ButtonRelease-1>", self.drag_end)
        g.bind("<Button-3>", self.grip_menu)
        self.bind_tip(g, lambda: [("head", "⋮", "Taskbar Tycoon", None, None),
                                  ("keys", [("Glisser", "déplacer la barre", FG),
                                            ("Clic droit", "guide, sauvegardes, options", MUTED)])])

        # argent
        mb = tk.Frame(bar, bg=BG, cursor="hand2", width=round(96 * s), height=Hi)
        mb.pack(side="left", padx=(round(4 * s), round(6 * s)))
        mb.pack_propagate(False)
        inner = tk.Frame(mb, bg=BG, cursor="hand2")
        inner.pack(expand=True, fill="x")
        # hiérarchie : le montant (gros, or) > le revenu (vert) > la jauge de la prochaine étoile
        self.money_lbl = tk.Label(inner, text="", font=(UIB, -round(Hi * 0.36)), fg=GOLD, bg=BG,
                                  anchor="w", cursor="hand2", bd=0, pady=0)
        self.money_lbl.pack(fill="x")
        self.rate_lbl = tk.Label(inner, text="", font=(UI, -round(Hi * 0.23)), fg=MUTED, bg=BG,
                                 anchor="w", cursor="hand2", bd=0, pady=0)
        self.rate_lbl.pack(fill="x")
        self.prog_c = tk.Canvas(inner, height=max(2, round(3 * s)), bg=BG, highlightthickness=0, bd=0)
        self.prog_c.pack(fill="x", padx=(0, round(8 * s)), pady=(round(3 * s), 0))
        for w in (mb, inner, self.money_lbl, self.rate_lbl, self.prog_c):
            w.bind("<Button-1>", self.on_money_click)
            self.bind_tip(w, self.money_tip, anchor=mb)

        # cases
        self.slots_frame = tk.Frame(bar, bg=BG)
        self.slots_frame.pack(side="left")

        cw = self.S + self.gap
        self.plus_c = tk.Canvas(bar, width=cw, height=Hi, bg=BG, highlightthickness=0, cursor="hand2")
        self.plus_c.pack(side="left")
        self.plus_c.bind("<Button-1>", self.on_buy_slot)
        self.plus_c.bind("<Enter>", lambda e: self.set_hover("plus"))
        self.plus_c.bind("<Leave>", lambda e: self.set_hover(None))
        self.bind_tip(self.plus_c, self.plus_tip)

        self.chest_c = tk.Canvas(bar, width=cw, height=Hi, bg=BG, highlightthickness=0, cursor="hand2")
        self.chest_c.bind("<Button-1>", lambda e: self.open_panel("cards"))
        self.chest_c.bind("<Enter>", lambda e: self.set_hover("chest"))
        self.chest_c.bind("<Leave>", lambda e: self.set_hover(None))
        self.bind_tip(self.chest_c, lambda: [
            ("head", "🎁", "Coffres de plans", None, None),
            ("big", f"x{self.g.chests}", "à ouvrir", ORANGE),
            ("text", "Chaque coffre contient une carte qui change les règles du jeu.", MUTED),
            ("sep",), ("keys", [("Clic", "ouvrir l'onglet Cartes", ORANGE)])])
        self.chest_shown = False

        self.star_c = tk.Canvas(bar, width=cw, height=Hi, bg=BG, highlightthickness=0, cursor="hand2")
        self.star_c.pack(side="left")
        self.star_c.bind("<Button-1>", lambda e: self.toggle_panel())
        self.star_c.bind("<Enter>", lambda e: self.set_hover("star"))
        self.star_c.bind("<Leave>", lambda e: self.set_hover(None))
        self.bind_tip(self.star_c, self.star_tip)

        self.close_c = tk.Label(bar, text="✕", font=(UI, -round(Hi * 0.26)), fg=MUTED, bg=BG,
                                cursor="hand2", padx=round(5 * s))
        self.close_c.pack(side="left", fill="y")
        self.close_c.bind("<Button-1>", lambda e: self.quit())
        self.close_c.bind("<Enter>", lambda e: self.close_c.config(fg=RED))
        self.close_c.bind("<Leave>", lambda e: self.close_c.config(fg=MUTED))
        self.bind_tip(self.close_c, lambda: [("keys", [("Clic", "sauvegarder et quitter", FG)])])

        self.rebuild_slots()
        root.bind_all("<MouseWheel>", self.on_wheel)

    def on_wheel(self, e):
        """Molette : fait défiler le panneau, ou améliore la tuile survolée (molette vers le haut)."""
        w = e.widget
        if isinstance(w, str):
            return
        root = str(self.panel.win) if self.panel else None
        if root and (str(w) == root or str(w).startswith(root + ".")):
            self.panel.on_wheel(e.delta)
            return "break"
        if w in self.slot_canvases and e.delta > 0:
            i = self.slot_canvases.index(w)
            if self.g.slots[i]:
                self.do_upgrade(i, 1)
            return "break"

    def rebuild_slots(self):
        for c in self.slot_canvases:
            c.destroy()
        self.slot_canvases = []
        for i in range(len(self.g.slots)):
            c = tk.Canvas(self.slots_frame, width=self.S + self.gap, height=self.Hi, bg=BG,
                          highlightthickness=0, cursor="hand2")
            c.pack(side="left")
            c.bind("<Enter>", lambda e, i=i: self.set_hover(i))
            c.bind("<Leave>", lambda e: self.set_hover(None))
            c.bind("<Button-1>", lambda e, i=i: self.on_slot_click(e, i))
            c.bind("<Shift-Button-1>", lambda e, i=i: self.on_slot_click(e, i, maxi=True))
            c.bind("<Control-Button-1>", lambda e, i=i: self.do_evolve(i))
            c.bind("<Button-3>", lambda e, i=i: self.on_slot_right(e, i))
            self.bind_tip(c, lambda i=i: self.slot_tip(i))
            self.slot_canvases.append(c)
        if len(self.g.slots) >= self.g.max_slots():
            self.plus_c.pack_forget()
        elif not self.plus_c.winfo_ismapped():
            self.plus_c.pack(side="left", before=self.star_c)
        self.hover = None

    # ----- dessin -----
    def draw_slot(self, i):
        c, g = self.slot_canvases[i], self.g
        c.delete("all")
        S0, p, gap, Hi = self.S, self.pad, self.gap, self.Hi
        fx = self.fx_of(i)
        scale = max(0.0, fx["scale"])
        if scale < 0.04:                # pas encore apparue (cascade)
            return
        S = S0 * scale
        cxm, cym = gap / 2 + S0 / 2 + fx["dx"], p + S0 / 2
        x1, y1, x2, y2 = cxm - S / 2, cym - S / 2, cxm + S / 2, cym + S / 2
        r = max(3, S / 5)
        hov = fx["hover"]
        fl = self.flash.get(i)
        flash_col = fl[1] if fl and fl[0] > time.time() else None
        s = g.slots[i]
        if s is None:
            rrect(c, x1, y1, x2, y2, r, fill=anim.lerp_color(BG2, "#2e2e3a", hov),
                  outline=flash_col or anim.lerp_color("#383846", "#5a5a70", hov), width=1)
            if g.card_value("bridge") and 0 < i < len(g.slots) - 1 and g.slots[i - 1] and g.slots[i + 1]:
                link = self.link_color(i - 1, i + 1)
                if link:   # le Pont relie les deux voisins par-dessus cette case
                    cy = (y1 + y2) / 2
                    lh = max(1, round(S * 0.05))
                    c.create_rectangle(0, cy - lh, S0 + gap, cy + lh, fill=link, outline="")
            c.create_text((x1 + x2) / 2, (y1 + y2) / 2 - 1, text="+", fill=anim.lerp_color(MUTED, FG, hov),
                          font=(UI, -max(1, round(S * 0.5))))
            self.draw_burst(c, fx, (x1 + x2) / 2, (y1 + y2) / 2)
            self.draw_coin(c, i, x1, y1, x2, y2)
            return
        b = g.form(s)
        col = b["color"]
        tier = s.get("t", 0)
        cy = (y1 + y2) / 2
        # liens de voisinage : vert = bonus, rouge = malus, orange = l'un gagne et l'autre perd
        lh = max(2, round(S * 0.07))
        for j, xa, xb in ((i - 1, 0, x1 + r), (i + 1, x2 - r, S0 + gap)):
            link = self.link_color(i, j)
            if link:
                c.create_rectangle(xa, cy - lh, xb, cy + lh, fill=link, outline="")
        fill = anim.lerp_color(col, shade(col, 1.25), max(hov, 1.0 if flash_col == GREEN else 0.0))
        if fx["flash"] > 0:             # éclat blanc à la construction / évolution
            fill = anim.lerp_color(fill, "#ffffff", fx["flash"] * 0.75)
        evolve_ready = g.can_evolve(i) and g.money >= g.evolve_cost(i)
        if flash_col == RED:
            outline, width = RED, 2
        elif evolve_ready:      # évolution payable : contour violet qui respire
            outline, width = anim.lerp_color(shade(VIOLET, 0.55), VIOLET, self.glow(1.4, phase=i * 0.07)), 2
        elif tier >= 2:
            outline, width = GOLD, 2
        else:
            outline, width = shade(col, 1.5), 1
        rrect(c, x1, y1, x2, y2, r, fill=fill, outline=outline, width=width)
        cy = (y1 + y2) / 2
        c.create_text((x1 + x2) / 2, cy - S * 0.07, text=b["icon"], fill="white",
                      font=(EMOJI, -max(1, round(S * 0.46))))
        lvl = str(s["lvl"])
        lf = (UIB, -max(1, round(S * 0.27)))
        c.create_text(x2 - 2, y2 + 0, anchor="se", text=lvl, fill="#000000", font=lf)
        c.create_text(x2 - 3, y2 - 1, anchor="se", text=lvl, fill="white", font=lf)
        if g.adjacency_mult(i) < 1:   # ce bâtiment est gêné par ses voisins
            mf = (UIB, -max(1, round(S * 0.24)))
            c.create_text(x1 + 3, y2 + 0, anchor="sw", text="▼", fill="#000000", font=mf)
            c.create_text(x1 + 2, y2 - 1, anchor="sw", text="▼", fill="#ff6b6b", font=mf)
        if g.money >= g.upgrade_cost(s):
            dr = max(3, round(S * 0.09))
            c.create_oval(x2 - 2 * dr - 1, y1 + 1, x2 - 1, y1 + 2 * dr + 1, fill=GREEN, outline=BG)
        if tier:                # un ★ par évolution, en haut à gauche
            pf = (UIB, -max(1, round(S * 0.22)))
            c.create_text(x1 + 3, y1 + 1, anchor="nw", text="★" * tier, fill="#000000", font=pf)
            c.create_text(x1 + 2, y1, anchor="nw", text="★" * tier, fill=GOLD, font=pf)
        self.draw_burst(c, fx, (x1 + x2) / 2, cy)
        self.draw_coin(c, i, x1, y1, x2, y2)

    def draw_burst(self, c, fx, cx, cy):
        if not fx["burst"]:
            return
        p, color = fx["burst"]
        rad = self.S * (0.32 + 0.34 * p)
        c.create_oval(cx - rad, cy - rad, cx + rad, cy + rad, outline=anim.lerp_color(color, BG, p),
                      width=max(1, round((1 - p) * 4 * self.scale)))

    def draw_coin(self, c, i, x1, y1, x2, y2):
        coin = self.g.coin
        if not coin or coin["slot"] != i:
            return
        now = time.perf_counter()
        bob = math.sin(now * 2 * math.pi / 1.3) * self.S * 0.04 if self.anim_on() else 0
        cx, cy = (x1 + x2) / 2, (y1 + y2) / 2 + bob
        R = self.S * 0.34 * max(0.0, self.coin_in)
        if R < 1:
            return
        # anneau qui se vide : temps restant pour la ramasser
        frac = max(0.0, min(1.0, coin["left"] / coin.get("life", COIN_LIFETIME)))
        ring = R + max(3, self.S * 0.08)
        c.create_arc(cx - ring, cy - ring, cx + ring, cy + ring, start=90, extent=-359.9 * frac,
                     style="arc", outline="#fff3b0" if frac > 0.3 else RED, width=max(2, round(self.S * 0.06)))
        spin = abs(math.cos(now * 2 * math.pi / 1.8)) if self.anim_on() else 1.0
        Rx = R * max(0.12, spin)        # la pièce tourne : elle s'aplatit puis revient
        face = GOLD if math.cos(now * 2 * math.pi / 1.8) >= 0 or not self.anim_on() else "#e0a920"
        c.create_oval(cx - Rx, cy - R, cx + Rx, cy + R, fill=face, outline="#b8860b", width=2)
        if spin > 0.45:
            c.create_oval(cx - Rx * 0.68, cy - R * 0.68, cx + Rx * 0.68, cy + R * 0.68, outline="#c99a1c", width=1)
            c.create_text(cx, cy, text="✦", fill="#7a5a00", font=(UIB, -max(1, round(R * 1.1 * spin))))

    def link_color(self, i, j):
        g = self.g
        if not (0 <= j < len(g.slots)):
            return None
        link = g.link(i, j)
        if not link:
            return None
        a, b = link
        # le Portail profite toujours de ses voisins (il copie leurs revenus)
        ci, cj = g.copy_part(g.slots[i]), g.copy_part(g.slots[j])
        if ci and not cj:
            a += ci
        if cj and not ci:
            b += cj
        if a == 0 and b == 0:
            return None
        if a >= 0 and b >= 0:
            return GREEN
        if a <= 0 and b <= 0:
            return RED
        return AMBER

    def draw_plus(self):
        c, g = self.plus_c, self.g
        c.delete("all")
        if len(g.slots) >= g.max_slots():
            return
        S, p, gap = self.S, self.pad, self.gap
        x1, y1, x2, y2 = gap // 2, p, gap // 2 + S, p + S
        ok = g.money >= g.slot_cost()
        hover = self.hover == "plus"
        rrect(c, x1, y1, x2, y2, max(4, S // 5), fill="#24302a" if ok else BG,
              outline=GREEN if ok else ("#55556a" if hover else "#33333f"), width=1)
        c.create_text((x1 + x2) / 2, y1 + S * 0.38, text="⊞", fill=GREEN if ok else MUTED,
                      font=(UI, -round(S * 0.42)))
        c.create_text((x1 + x2) / 2, y2 - S * 0.16, text=fmt(g.slot_cost()), fill=GREEN if ok else MUTED,
                      font=(UI, -round(S * 0.21)))

    def draw_chest(self):
        c, g = self.chest_c, self.g
        show = g.chests > 0 and g.feature("cards")
        if show != self.chest_shown:
            if show:
                c.pack(side="left", before=self.star_c)
            else:
                c.pack_forget()
            self.chest_shown = show
        if not show:
            return
        c.delete("all")
        S, p, gap = self.S, self.pad, self.gap
        x1, y1, x2, y2 = gap // 2, p, gap // 2 + S, p + S
        hover = self.hover == "chest"
        rrect(c, x1, y1, x2, y2, max(4, S // 5),
              fill="#4a3412" if hover else anim.lerp_color("#33250e", "#4a3412", self.glow(1.8)),
              outline="#ffb340", width=1)
        hop = -abs(math.sin(time.perf_counter() * math.pi / 1.1)) * S * 0.06 if self.anim_on() else 0
        c.create_text((x1 + x2) / 2, y1 + S * 0.40 + hop, text="🎁", fill="#ffb340",
                      font=(EMOJI, -round(S * 0.42)))
        c.create_text((x1 + x2) / 2, y2 - S * 0.15, text=f"x{g.chests}", fill="#ffb340",
                      font=(UIB, -round(S * 0.22)))

    def draw_star(self):
        c, g = self.star_c, self.g
        c.delete("all")
        S, p, gap = self.S, self.pad, self.gap
        x1, y1, x2, y2 = gap // 2, p, gap // 2 + S, p + S
        gain = g.stars_gain()
        ready = gain >= 1
        hover = self.hover == "star" or self.panel is not None
        if ready:
            fill = "#5a4810" if hover else anim.lerp_color("#3a2f0b", "#5f4c12", self.glow(1.6))
            outline = anim.lerp_color(shade(STAR, 0.7), STAR, self.glow(1.6))
        else:
            fill = "#2c2c36" if hover else BG2
            outline = "#383846"
        rrect(c, x1, y1, x2, y2, max(4, S // 5), fill=fill, outline=outline, width=1)
        c.create_text((x1 + x2) / 2, y1 + S * (0.40 if ready else 0.5), text="⭐",
                      fill=STAR if ready else MUTED, font=(EMOJI, -round(S * (0.42 if ready else 0.46))))
        if ready:
            c.create_text((x1 + x2) / 2, y2 - S * 0.15, text=f"+{fmt(gain)}", fill=STAR,
                          font=(UIB, -round(S * 0.22)))
        if g.relics_gain() >= 1:   # Transcendance disponible : pastille violette
            dr = max(3, round(S * 0.10))
            c.create_oval(x1 + 1, y1 + 1, x1 + 2 * dr + 1, y1 + 2 * dr + 1,
                          fill=anim.lerp_color(shade(VIOLET, 0.6), VIOLET, self.glow(1.2)), outline=BG)

    def refresh_ui(self):
        g = self.g
        border = "#d0453a" if g.challenge else (g.biome_data()["color"] or BORDER)
        if self.root.cget("bg") != border:
            self.root.configure(bg=border)
        if len(self.slot_canvases) != len(g.slots):
            self.rebuild_slots()
        self.glowing = [i for i, sl in enumerate(g.slots) if sl and g.can_evolve(i) and g.money >= g.evolve_cost(i)]
        frenzy = g.buffs.get("frenzy")
        if frenzy:
            self.rate_lbl.config(text=f"🔥 x{FRENZY_MULT} · {int(frenzy) + 1} s", fg=ORANGE)
        else:
            self.rate_lbl.config(text=f"+{fmt(g.income())}/s", fg=GREEN if g.income() > 0 else MUTED)
        for i in range(len(self.slot_canvases)):
            self.draw_slot(i)
        self.draw_plus()
        self.draw_chest()
        self.draw_star()
        if self.tip_src and self.tip and not self.hidden:
            self.tip_update()
        if self.picker:
            self.picker.refresh()
        if self.panel:
            self.panel.refresh()
        self.announce_unlocks()
        self.announce_achievements()

    # ----- infobulles -----
    def bind_tip(self, widget, src, anchor=None):
        widget.bind("<Enter>", lambda e: self.tip_show(src, anchor or widget), add="+")
        widget.bind("<Leave>", lambda e: self.tip_hide(), add="+")

    def tip_show(self, src, widget):
        if self.menu_open or self.drag:
            return
        self.tip_src, self.tip_widget = src, widget
        if not self.tip:
            t = self.tip = tk.Toplevel(self.root)
            t.overrideredirect(True)
            t.attributes("-topmost", True)
            t.configure(bg=BORDER)
            self.tipview = RichTip(t, self.scale)
            self.tipview.frame.pack(padx=1, pady=1)
        was_hidden = self.tip.state() == "withdrawn" or not getattr(self, "_tip_shown", False)
        self._tip_shown = True
        self.tip_update()
        if was_hidden and self.anim_on():
            self.tip.attributes("-alpha", 0.0)
        self.tip.deiconify()
        set_topmost(self.tip)
        if was_hidden and self.anim_on():
            self.anim.tween("tip", 0.13, lambda p: self.tip.attributes("-alpha", p))

    def tip_update(self):
        try:
            spec = self.tip_src()
        except Exception:
            self.on_error(*sys.exc_info())
            spec = ""
        self.tipview.render(spec)
        self.place_popup(self.tip, self.tip_widget)

    def tip_hide(self):
        self.tip_src = None
        self.anim.cancel("tip")
        if self.tip:
            self.tip.withdraw()

    def money_tip(self):
        g = self.g
        frenzy = g.buffs.get("frenzy")
        inc = g.income()
        spec = [("head", "💰", "Argent", None, None),
                ("big", f"+{fmt(inc)}/s", f"🔥 Frénésie x{FRENZY_MULT} !" if frenzy else "de revenus",
                 ORANGE if frenzy else (GREEN if inc > 0 else MUTED)),
                ("kv", "Multiplicateur global", fmt_mult(g.mult()), GREEN),
                ("kv", "Gagné cette partie", fmt(g.run_earned), GOLD)]
        prog = self.progress_value()
        if g.challenge:
            c = CHMAP[g.challenge["id"]]
            spec.append(("bar", prog, CORAL, f"Défi · {c['icon']} {c['name']}",
                         f"{fmt(g.run_earned)} / {fmt(c['target'])}"))
        else:
            spec.append(("bar", prog, STAR, "Vers la prochaine étoile", f"{prog * 100:.0f} %"))
        if g.feature("biomes"):
            b = g.biome_data()
            spec.append(("kv", "Biome", f"{b['icon']} {b['name']}", b["color"] or MUTED))
        click = "désactivé (défi Zen)" if g.in_challenge("zen") else f"gagner +{fmt(g.click_value())}"
        spec += [("sep",), ("keys", [("Clic", click, GOLD)])]
        return spec

    def slot_tip(self, i):
        g = self.g
        if i >= len(g.slots):
            return ""
        coin = g.coin
        if coin and coin["slot"] == i:
            left = max(0.0, coin["left"])
            frac = left / coin.get("life", COIN_LIFETIME)
            return [("head", "🪙", "Pièce dorée", f"{int(left) + 1} s", GOLD),
                    ("bar", frac, GOLD if frac > 0.3 else RED, "Temps pour la ramasser", f"{int(left) + 1} s"),
                    ("text", "Frénésie, Jackpot, Coup de main, Coffre… ou Étoile filante !", MUTED),
                    ("sep",), ("keys", [("Clic", "la ramasser", GOLD)])]
        s = g.slots[i]
        if s is None:
            keys = [("Clic", "construire ici", FG)]
            if g.feature("guide"):
                keys.append(("Clic droit ⋮", "guide des voisins", MUTED))
            return [("head", "＋", "Case libre", None, None),
                    ("text", "Ses voisins directs renforceront (vert) ou gêneront (rouge) le bâtiment posé "
                             "ici : le menu Construire montre l'effet avant d'acheter.", MUTED),
                    ("sep",), ("keys", keys)]

        b = g.form(s)
        tier = s.get("t", 0)
        inc, total = g.slot_income(i), g.income()
        badge = ("★" * tier + "  " if tier else "") + f"Nv {s['lvl']}"
        spec = [("head", b["icon"], b["name"], badge, GOLD if tier >= 2 else (VIOLET if tier else MUTED))]
        if inc > 0:
            pct = inc / total * 100 if total > 0 else 0
            share = (f"{pct:.0f} % de ta production" if pct >= 9.5 else
                     f"{pct:.1f} % de ta production" if pct >= 0.1 else "moins de 0.1 % de ta production")
            spec.append(("big", f"{fmt(inc)}/s", share, GREEN))
        else:
            spec.append(("big", "0/s", "ses voisins l'empêchent de produire", RED))
        if tier:
            fam = BMAP[s["b"]]
            spec.append(("text", f"{'★' * tier} Évolution de {fam['icon']} {fam['name']}", VIOLET))

        # ce qui augmente (vert) ou diminue (rouge) son revenu
        mods = []
        adj = {}
        for label, p in g.adjacency(i):
            adj[label] = adj.get(label, 0) + p
        for label, p in adj.items():
            mods.append(("kv", f"Voisin · {label}", f"{p * 100:+.0f} %", GREEN if p > 0 else RED))
        corner = g.cornerstone_bonus(i)
        if corner:
            mods.append(("kv", "Carte · Pierre angulaire", f"+{corner * 100:.0f} %", ORANGE))
        boost = g.card_value("boost", s["b"])
        if boost:
            mods.append(("kv", "Cartes", f"+{boost * 100:.0f} %", ORANGE))
        bb = g.biome_boost(s["b"])
        if bb != 1:
            mods.append(("kv", f"Biome · {g.biome_data()['name']}", f"x{bb:g}", GREEN if bb > 1 else RED))
        if g.aura_mult() > 1:
            mods.append(("kv", "Recherche (toute la barre)", f"+{(g.aura_mult() - 1) * 100:.0f} %", GREEN))
        part = g.copy_part(s)
        if part:
            extra = g.copied_income(i) * g.aura_mult() * g.mult()
            mods.append(("kv", f"Écho : copie {part * 100:g} % des voisins", f"+{fmt(extra)}/s", INFO))
        if g.aura(s):
            mods.append(("kv", "Donne à toute la barre", f"+{g.aura(s) * 100:g} %", INFO))
        if mods:
            spec += [("sep",)] + mods

        # ce qui arrive ensuite
        nm = g.next_milestone(s["lvl"])
        if nm:
            prev = max([0] + [m for m in g.milestones() if m <= s["lvl"]])
            spec.append(("bar", (s["lvl"] - prev) / max(1, nm - prev), GOLD, "Prochain palier : revenu x2",
                         f"niveau {nm}"))
        nxt = g.next_form(s) if g.feature("evolutions") else None
        if nxt and g.can_evolve(i):
            ok = g.money >= g.evolve_cost(i)
            spec.append(("kv", f"Évolution : {nxt['icon']} {nxt['name']}", fmt(g.evolve_cost(i)),
                         VIOLET if ok else RED))
        elif nxt:
            spec.append(("kv", "Évolution", f"niveau {EVOLVE_LEVEL} → {nxt['icon']} {nxt['name']}", VIOLET))

        # commandes
        if g.in_challenge("builder"):
            spec += [("sep",), ("text", "⚔ Défi Sans améliorations : tout reste niveau 1.", CORAL),
                     ("keys", [("Clic droit", "options", MUTED)])]
            return spec
        cost = g.upgrade_cost(s)
        keys = [("Clic · molette ↑", f"améliorer   {fmt(cost)}", GOLD if g.money >= cost else RED)]
        n, tot = g.upgrade_max_preview(i)
        if n > 1:
            keys.append(("Maj+clic", f"+{n} niveaux   {fmt(tot)}", GOLD))
        if nxt and g.can_evolve(i):
            keys.append(("Ctrl+clic", "faire évoluer", VIOLET))
        keys.append(("Clic droit", "déplacer, vendre…", MUTED))
        spec += [("sep",), ("keys", keys)]
        return spec

    def plus_tip(self):
        g = self.g
        cost = g.slot_cost()
        ok = g.money >= cost
        return [("head", "⊞", "Nouvelle case", f"{len(g.slots)}/{g.max_slots()}", MUTED),
                ("big", fmt(cost), "le prix", GOLD if ok else RED),
                ("text", "Une case de plus = un bâtiment de plus… et de nouveaux voisins.", MUTED),
                ("sep",), ("keys", [("Clic", "acheter" if ok else "pas encore assez d'argent", GOLD if ok else RED)])]

    def star_tip(self):
        g = self.g
        gain = g.stars_gain()
        spec = [("head", "⭐", "Renaissance", None, None)]
        if gain >= 1:
            spec.append(("big", f"+{fmt(gain)} ⭐", "à gagner en renaissant", STAR))
        else:
            spec.append(("bar", g.run_earned / g.next_star_at(), STAR, "Vers la prochaine étoile",
                         f"{fmt(g.run_earned)} / {fmt(g.next_star_at())}"))
        spec.append(("kv", "Étoiles à dépenser", fmt(g.stars), STAR))
        spec.append(("kv", "Bonus des étoiles", f"+{fmt(g.stars_total * g.star_bonus() * 100)} %", GREEN))
        if g.relics_gain() >= 1:
            spec.append(("kv", "Transcendance prête", f"+{fmt(g.relics_gain())} ◆", VIOLET))
        elif g.relics_total:
            spec.append(("kv", "Bonus des reliques", f"+{fmt(g.relics_total * RELIC_BONUS * 100)} %", VIOLET))
        working = [p["icon"] for p in PERKS
                   if p["id"] in ("foreman", "architect", "accountant") and g.automation_on(p["id"])]
        if working:
            spec.append(("kv", "Automates au travail", " ".join(working), INFO))
        if g.challenge:
            c = CHMAP[g.challenge["id"]]
            spec.append(("kv", "Défi en cours", f"{c['icon']} {c['name']}", CORAL))
        spec += [("sep",), ("keys", [("Clic", "ouvrir le panneau", FG)])]
        return spec

    # ----- toast -----
    def toast(self, text, ms=4000, color=FG, on_click=None, urgent=False):
        if self.toast_win and urgent:   # réponse à un clic : passe devant le toast affiché
            self.toast_win.destroy()
            self.toast_win = None
        if self.toast_win:      # un toast à la fois : les suivants attendent leur tour
            self.toast_queue.append((text, ms, color, on_click))
            return
        t = self.toast_win = tk.Toplevel(self.root)
        t.overrideredirect(True)
        t.attributes("-topmost", True)
        t.configure(bg=BORDER)
        self.build_toast(t, text, color, on_click)
        self.place_popup(t, self.money_lbl)
        self.fade_in(t, dy=12, duration=0.24)

        def kill(win=t):
            if self.toast_win is not win:
                return
            self.toast_win = None
            self.fade_out(win, dy=8, duration=0.18)
            if self.toast_queue:
                nxt = self.toast_queue.pop(0)
                self.root.after(260, lambda: self.toast(*nxt))

        def click(e):
            kill()
            if on_click:
                on_click()
        t.after(ms, kill)

        def bind_all_children(w):
            w.bind("<Button-1>", click)
            for c in w.winfo_children():
                bind_all_children(c)
        bind_all_children(t)

    def build_toast(self, t, text, color, on_click):
        """« ICÔNE  Titre » sur la 1re ligne (en couleur), le reste en gris dessous ; liseré coloré à gauche."""
        f = Fonts(self.scale)
        s = self.scale
        lines = text.split("\n")
        title, body = lines[0], "\n".join(lines[1:])
        icon = ""
        if "  " in title[:4]:                    # « 🏆  Succès : … » -> icône séparée
            icon, title = title.split("  ", 1)
        if not body and "   ·   " in title:      # « titre   ·   détail » -> détail en dessous
            title, body = title.split("   ·   ", 1)
            body = body.replace("   ·   ", "  ·  ")
        box = tk.Frame(t, bg=BG2)
        box.pack(padx=1, pady=1)
        tk.Frame(box, bg=color, width=max(3, round(3 * s))).pack(side="left", fill="y")
        if icon:
            tk.Label(box, text=icon.strip(), font=f.emoji(18), fg=color, bg=BG2) \
                .pack(side="left", padx=(round(10 * s), 0))
        txt = tk.Frame(box, bg=BG2)
        txt.pack(side="left", padx=(round(8 * s), round(12 * s)), pady=round(6 * s))
        tk.Label(txt, text=title.strip(), font=f(13, True), fg=color, bg=BG2, anchor="w", justify="left") \
            .pack(anchor="w")
        if body:
            tk.Label(txt, text=body.strip(), font=f(11), fg=MUTED, bg=BG2, anchor="w", justify="left",
                     wraplength=round(440 * s)).pack(anchor="w")
        if on_click:
            tk.Label(box, text="›", font=f(18, True), fg=DIM, bg=BG2).pack(side="right", padx=(0, round(10 * s)))
        for w in [t] + list(t.winfo_children()):
            w.configure(cursor="hand2" if on_click else "")

    # ----- pièce dorée -----
    def on_coin(self, g, i, effect, value):
        self.tip_hide()
        self.set_flash(i, GREEN)
        if effect == "frenzy":
            text, color = f"🔥  Frénésie : revenus x{FRENZY_MULT}\npendant {value} secondes", ORANGE
        elif effect == "jackpot":
            text, color = f"💰  Jackpot : +{fmt(value)}", GOLD
        elif effect == "helper":
            b = g.form(g.slots[i])
            text, color = f"🛠  Coup de main : +{value} niveaux\npour {b['icon']} {b['name']}", GREEN
        elif effect == "chest":
            text, color = "🎁  Coffre de plans !\nÀ ouvrir dans l'onglet 🎴 Cartes", ORANGE
        else:
            text, color = f"🌠  Étoile filante : +{fmt(value)} ⭐", STAR
        self.toast(text, 4000, color, urgent=True,
                   on_click=(lambda: self.open_panel("cards")) if effect == "chest" else None)
        self.burst(i, GOLD)
        tile = self.slot_canvases[i] if i < len(self.slot_canvases) else None
        if effect == "jackpot":
            self.float_text(f"+{fmt(value)}", GOLD, big=True)
        else:
            short = {"frenzy": f"🔥 x{FRENZY_MULT}", "helper": f"+{value} niv.", "chest": "🎁 +1",
                     "shooting_star": f"+{fmt(value)} ⭐"}[effect]
            self.float_text(short, color, anchor=tile)
        self.refresh_ui()

    # ----- succès -----
    def on_achievement(self, g, aid):
        self.ach_unseen += 1
        if g.feature("achievements"):      # avant, ils comptent en silence (annoncés au déblocage)
            self.ach_pending.append(aid)

    def on_unlock(self, g, fid):
        self.unlock_pending.append(fid)
        tab = FMAP[fid].get("tab")
        if tab:
            self.new_tabs.add(tab)
        if fid == "achievements":
            self.ach_pending = []          # résumés dans l'annonce du déblocage

    def announce_unlocks(self):
        if not self.unlock_pending or time.time() < self.ach_announce_at:
            return
        ids, self.unlock_pending = self.unlock_pending, []
        g = self.g
        if len(ids) >= 3:                   # vieille sauvegarde : un seul résumé
            names = ", ".join(FMAP[f]["icon"] + " " + FMAP[f]["name"] for f in ids)
            self.toast(f"✨  {len(ids)} nouveautés débloquées\n{names}", 9000, INFO,
                       on_click=lambda: self.open_panel("rebirth"))
            return
        for fid in ids:
            f = FMAP[fid]
            extra = ""
            if fid == "achievements" and g.achievements:
                extra = f"  Tu en as déjà {len(g.achievements)} !"
            elif fid == "cards" and g.chests:
                extra = f"  Tu as déjà {g.chests} coffre{'s' if g.chests > 1 else ''} à ouvrir !"
            tab = f.get("tab")
            action = (lambda t=tab: self.open_panel(t)) if tab else (self.show_guide if fid == "guide" else None)
            self.toast(f"✨  Nouveau : {f['icon']} {f['name']}\n{f['desc']}{extra}", 9000, INFO,
                       on_click=action)

    def announce_achievements(self):
        if not self.ach_pending or time.time() < self.ach_announce_at:
            return
        ids, self.ach_pending = self.ach_pending, []
        bonus = len(ids) * ACH_BONUS * 100
        if len(ids) == 1:
            a = AMAP[ids[0]]
            text = f"🏆  Succès : {a['name']}\n+{bonus:g} % de revenus pour toujours · {a['desc']}"
        else:
            names = ", ".join(AMAP[a]["name"] for a in ids[:3]) + ("…" if len(ids) > 3 else "")
            text = f"🏆  {len(ids)} succès débloqués !\n+{bonus:g} % de revenus pour toujours · {names}"
        self.toast(text, 6000, GOLD, on_click=lambda: self.open_panel("ach"))

    # ----- menus -----
    def new_menu(self, parent=None):
        return tk.Menu(parent or self.root, tearoff=0, bg=BG2, fg=FG, activebackground=ACCENT,
                       activeforeground="white", disabledforeground="#62626f",
                       font=(UI, -round(14 * self.scale)), bd=0, relief="flat")

    def popup(self, m, e):
        self.tip_hide()
        self.menu_open = True
        try:
            m.tk_popup(e.x_root, e.y_root)
        finally:
            m.grab_release()
            self.menu_open = False

    def build_menu(self, e, i):
        """Menu Construire : tableau gain / voisinage / prix (voir picker.py)."""
        self.close_picker(animate=False)
        if i >= len(self.g.slots) or self.g.slots[i] is not None:
            return
        self.tip_hide()
        self.menu_open = True
        p = self.picker = BuildPicker(self, i)
        self.place_popup(p.win, self.slot_canvases[i])
        set_topmost(p.win)
        self.fade_in(p.win, dy=10, duration=0.18)
        p.grab()

    def close_picker(self, animate=True):
        if not self.picker:
            return
        p, self.picker = self.picker, None
        self.menu_open = False
        try:
            p.win.grab_release()
        except tk.TclError:
            pass
        if self.hidden or not animate:
            p.win.destroy()
        else:
            self.fade_out(p.win, dy=8, duration=0.14)

    def building_menu(self, e, i):
        g = self.g
        s = g.slots[i]
        b = g.form(s)
        m = self.new_menu()
        m.add_command(label=f"{b['icon']}  {b['name']} — niveau {s['lvl']}", state="disabled")
        m.add_separator()
        nxt = g.next_form(s) if g.feature("evolutions") else None
        if nxt:
            if g.can_evolve(i):
                ecost = g.evolve_cost(i)
                m.add_command(label=f"🦋  Faire évoluer en {nxt['icon']} {nxt['name']}  (revenu de base x{TIER_INCOME},"
                                    " niveau 1)", accelerator=fmt(ecost),
                              state="normal" if g.money >= ecost else "disabled",
                              command=lambda: self.do_evolve(i))
            else:
                m.add_command(label=f"🦋  Évolution au niveau {EVOLVE_LEVEL} : {nxt['icon']} {nxt['name']}",
                              state="disabled")
            m.add_separator()
        cost = g.upgrade_cost(s)
        m.add_command(label="⬆  Améliorer", accelerator=fmt(cost),
                      state="normal" if g.money >= cost else "disabled",
                      command=lambda: self.do_upgrade(i, 1))
        n, total = g.upgrade_max_preview(i)
        m.add_command(label=f"⏫  Améliorer au max (+{n})", accelerator=fmt(total) if n else "",
                      state="normal" if n else "disabled", command=lambda: self.do_upgrade(i, 1000))
        m.add_separator()
        m.add_command(label="◀  Déplacer à gauche", state="normal" if i > 0 else "disabled",
                      command=lambda: self.do_swap(i, i - 1))
        m.add_command(label="▶  Déplacer à droite", state="normal" if i + 1 < len(g.slots) else "disabled",
                      command=lambda: self.do_swap(i, i + 1))
        if g.feature("guide"):
            m.add_command(label="📖  Guide des voisins…", command=self.show_guide)
        m.add_separator()
        m.add_command(label="💸  Vendre", accelerator=f"+{fmt(g.sell_value(i))}",
                      command=lambda: self.do_sell(i))
        self.popup(m, e)

    def automation_menu(self, parent):
        g = self.g
        sub = self.new_menu(parent)
        self.auto_vars = {}         # gardées en vie tant que le menu existe
        for p in PERKS:
            if p["id"] not in ("foreman", "architect", "accountant") or not g.perk_available(p["id"]):
                continue
            owned = g.perk(p["id"]) > 0
            var = tk.BooleanVar(value=bool(g.auto.get(p["id"], True)))
            self.auto_vars[p["id"]] = var
            sub.add_checkbutton(label=f"{p['icon']}  {p['name']}" + ("" if owned else "   (boutique d'étoiles)"),
                                variable=var, state="normal" if owned else "disabled",
                                command=lambda k=p["id"], v=var: self.set_auto(k, v.get()))
        sub.add_separator()
        sub.add_command(label="Le Comptable renaît quand le gain atteint :", state="disabled")
        self.ratio_var = tk.DoubleVar(value=float(g.auto.get("ratio", ACCOUNTANT_RATIOS[0])))
        for r in ACCOUNTANT_RATIOS:
            sub.add_radiobutton(label=f"      +{r * 100:.0f} % de tes étoiles", variable=self.ratio_var, value=r,
                                command=lambda r=r: self.set_auto("ratio", r))
        b = BIOME_MAP.get(g.auto.get("biome"), BIOME_MAP["plains"])
        sub.add_command(label=f"Son biome : {b['icon']} {b['name']} (ton dernier choix, sinon Plaine)",
                        state="disabled")
        return sub

    def set_auto(self, key, value):
        self.g.auto[key] = value
        self.save()
        self.refresh_ui()

    def on_challenge_start(self, g, cid):
        c = CHMAP[cid]
        self.flash.clear()
        self.after_change(rebuild=True)
        self.cascade_in()
        self.backup("defi")
        self.toast(f"⚔  Défi lancé : {c['icon']} {c['name']}\nObjectif : {c['goal_text']} · {c['rule']}", 7000,
                   CORAL)

    def on_challenge_done(self, g, cid):
        c = CHMAP[cid]
        self.after_change(rebuild=True)
        self.save()
        self.toast(f"🏆  Défi réussi : {c['icon']} {c['name']} !\nRécompense pour toujours : {c['reward']}", 8000,
                   GOLD, urgent=True)

    def on_challenge_failed(self, g, cid, reason):
        c = CHMAP[cid]
        self.after_change(rebuild=True)
        self.save()
        if reason != "abandon":
            self.toast(f"⌛  Défi échoué : {c['icon']} {c['name']}\n{reason.capitalize()} · tu peux le retenter "
                       "depuis l'onglet ⚔ Défis.", 6000, RED, urgent=True)

    def on_auto_rebirth(self, g, gain, biome):
        if self.panel:
            self.panel.close_biome_choice()
        self.flash.clear()
        self.after_change(rebuild=True)
        self.cascade_in()
        self.backup("comptable")
        b = g.biome_data()
        self.toast(f"🧮  Renaissance automatique : +{fmt(gain)} ⭐\nLe Comptable a relancé une partie · biome "
                   f"{b['icon']} {b['name']}", 6000, STAR)

    def saves_menu(self, parent):
        sub = self.new_menu(parent)
        sub.add_command(label="📋  Copier ma sauvegarde (export)", command=self.export_save)
        sub.add_command(label="📥  Coller une sauvegarde (import)…", command=self.import_save)
        sub.add_separator()
        sub.add_command(label="💾  Créer une sauvegarde de secours", command=lambda: self.backup("manuelle", True))
        sub.add_command(label="📂  Ouvrir le dossier des sauvegardes", command=self.open_backups)
        return sub

    def toggle_anim(self):
        on = bool(self.anim_var.get())
        self.settings["anim"] = on
        self.anim.enabled = on
        if not on:
            self.anim.finish_all()
        self.save()
        self.refresh_ui()

    def backup(self, tag="auto", announce=False):
        self.save()
        try:
            path = savefile.backup_save(tag)
            self._last_backup = time.time()
        except Exception:
            self.on_error(*sys.exc_info())
            path = None
        if announce:
            self.toast("💾  Sauvegarde de secours créée" if path else "💾  Impossible de créer la sauvegarde",
                       3500, GREEN if path else RED)

    def export_save(self):
        text = savefile.export_text(self.save_data())
        self.root.clipboard_clear()
        self.root.clipboard_append(text)
        self.root.update()
        self.toast(f"📋  Sauvegarde copiée\nElle est dans ton presse-papiers ({len(text)} caractères) : "
                   "colle-la où tu veux pour la garder.", 5000, GREEN)

    def import_save(self):
        try:
            text = self.root.clipboard_get()
        except tk.TclError:
            text = ""
        try:
            data = savefile.import_text(text)
        except ValueError as ex:
            self.toast(f"📥  Import impossible\n{ex}", 5000, RED)
            return
        summary = (f"{fmt(data.get('total_earned', 0))} gagnés au total · {fmt(data.get('stars_total', 0))} étoiles"
                   f" · {len(data.get('achievements') or {})} succès")
        if not messagebox.askyesno("Taskbar Tycoon", "Remplacer ta partie par celle du presse-papiers ?\n\n"
                                   f"{summary}\n\nUne sauvegarde de secours de ta partie actuelle sera faite "
                                   "avant.", parent=self.root):
            return
        self.backup("avant-import")
        self.g.from_dict(data)
        self.g.coin = None
        self.g.buffs.clear()
        self.shown_money = None
        self.close_panel()
        self.close_guide()
        self.after_change(rebuild=True)
        self.cascade_in()
        self.save()
        self.toast("📥  Sauvegarde importée !", 4000, GREEN)

    def open_backups(self):
        try:
            os.makedirs(savefile.backups_dir(), exist_ok=True)
            os.startfile(savefile.backups_dir())
        except Exception as ex:
            self.toast(f"📂  Impossible d'ouvrir le dossier\n{ex}", 4000, RED)

    def grip_menu(self, e):
        m = self.new_menu()
        g = self.g
        if g.feature("guide"):
            m.add_command(label="📖  Guide des voisins", command=self.show_guide)
        if any(g.feature(a) for a in ("foreman", "architect", "accountant")):
            m.add_cascade(label="🤖  Automatisation", menu=self.automation_menu(m))
        m.add_cascade(label="💾  Sauvegardes", menu=self.saves_menu(m))
        self.anim_var = tk.BooleanVar(value=self.anim_on())
        m.add_checkbutton(label="✨  Animations", variable=self.anim_var, command=self.toggle_anim)
        m.add_separator()
        m.add_command(label="Replacer sur la barre des tâches", command=self.reset_position)
        self.startup_var = tk.BooleanVar(value=os.path.exists(STARTUP_LNK))
        m.add_checkbutton(label="Lancer au démarrage de Windows", variable=self.startup_var,
                          command=self.toggle_startup)
        m.add_separator()
        m.add_command(label="Réinitialiser la partie…", command=self.hard_reset)
        m.add_command(label="Quitter", command=self.quit)
        self.popup(m, e)

    # ----- actions -----
    def set_flash(self, i, color):
        self.flash[i] = (time.time() + 0.18, color)
        self.root.after(200, self.refresh_ui)

    def set_hover(self, key):
        prev, self.hover = self.hover, key
        for k, target in ((prev, 0.0), (key, 1.0)):
            if isinstance(k, int):
                start = self.fx_of(k)["hover"]
                self.tile_tween(k, "hov", 0.14,
                                lambda f, p, a=start, b=target: f.__setitem__("hover", anim.lerp(a, b, p)))
            elif k is not None:
                self.mark(k)

    def after_change(self, rebuild=False):
        if rebuild:
            self.close_picker(animate=False)     # les cases ont changé : le menu ouvert n'a plus de sens
            self.rebuild_slots()
        self.refresh_ui()

    def on_money_click(self, e):
        if self.g.in_challenge("zen"):
            self.toast("🧘  Défi Zen : pas de clics !\nIci, seuls tes bâtiments produisent.", 2500, CORAL)
            return
        v = self.g.click()
        if v:
            self.float_text(f"+{fmt(v)}", GOLD)
        self.money_lbl.config(fg="white")
        self.root.after(110, lambda: self.money_lbl.config(fg=GOLD))
        self.refresh_ui()

    def on_slot_click(self, e, i, maxi=False):
        if i >= len(self.g.slots):
            return
        if self.g.collect_coin(i):
            return "break"
        if self.g.slots[i] is None:
            self.build_menu(e, i)
        else:
            self.do_upgrade(i, 1000 if maxi else 1)
        return "break"

    def on_slot_right(self, e, i):
        if i >= len(self.g.slots):
            return
        if self.g.slots[i] is None:
            self.build_menu(e, i)
        else:
            self.building_menu(e, i)

    def do_build(self, i, bid):
        if self.g.build(i, bid):
            self.set_flash(i, GREEN)
        self.refresh_ui()

    def do_upgrade(self, i, n):
        ok = self.g.upgrade(i, n)       # le rebond vient de l'événement « upgrade »
        if not ok:
            self.set_flash(i, RED)
            self.shake(i)
        self.refresh_ui()

    def do_evolve(self, i):
        g = self.g
        if i >= len(g.slots) or not g.slots[i]:
            return "break"
        before = g.form(g.slots[i])
        new_form = not g.next_form(g.slots[i]) or g.next_form(g.slots[i])["id"] not in g.forms_seen
        if g.evolve(i):
            after = g.form(g.slots[i])
            self.set_flash(i, GREEN)
            self.toast(f"🦋  Évolution : {after['icon']} {after['name']} !\n{before['icon']} {before['name']} "
                       f"devient {after['name']} · revenu de base x{TIER_INCOME}"
                       + (" · nouvelle forme découverte" if new_form else ""), 5000, VIOLET, urgent=True)
        else:
            self.set_flash(i, RED)
            self.shake(i)
        self.refresh_ui()
        return "break"

    def do_swap(self, i, j):
        self.g.swap(i, j)
        self.pop(i, "bump")
        self.pop(j, "bump")
        self.refresh_ui()

    def do_sell(self, i):
        self.g.sell(i)
        self.pop(i, "bump")
        self.refresh_ui()

    def on_buy_slot(self, e):
        if self.g.buy_slot():
            self.after_change(rebuild=True)
            self.pop(len(self.slot_canvases) - 1, "in")
            self.save()

    def toggle_panel(self):
        if self.panel:
            self.close_panel()
        else:
            self.open_panel("rebirth")

    def open_panel(self, tab):
        if tab in TAB_UNLOCK and not self.g.feature(TAB_UNLOCK[tab]):
            tab = "rebirth"
        if self.panel:
            self.panel.show(tab)
        else:
            self.tip_hide()
            self.panel = RebirthPanel(self, tab)
            set_topmost(self.panel.win)
            self.fade_in(self.panel.win, dy=18, duration=0.26)
        self.refresh_ui()

    # ----- guide des voisins -----
    def guide_effects(self, fid):
        """Effets reçus par la forme fid de chaque voisin, cartes comprises : liste de (texte, couleur)."""
        g = self.g
        fam = FORMS[fid]["family"]
        out = []
        same = sum(p for _, p in g.neighbor_effects(fid, fid))
        if same:
            out.append((same, f"{same * 100:+.0f} % {FORMS[fid]['icon']} même famille"))
        wild = g.wildcard(fid)
        if wild:
            out.append((wild, f"{wild * 100:+.0f} % par voisin différent"))
        for nb in BUILDINGS:
            if nb["id"] == fam or not g.building_unlocked(nb["id"]):
                continue
            base = sum(p for _, p in g.neighbor_effects(fid, nb["id"])) - wild
            if abs(base) > 1e-9:
                out.append((base, f"{base * 100:+.0f} % {nb['icon']} {nb['name']}"))
            for nf in g.forms_seen:     # une forme voisine qui change la donne
                if FORMS[nf]["family"] != nb["id"]:
                    continue
                v = sum(p for _, p in g.neighbor_effects(fid, nf)) - wild
                if abs(v - base) > 1e-9:
                    out.append((v, f"{v * 100:+.0f} % {FORMS[nf]['icon']} {FORMS[nf]['name']}"))
        rows = [(t, GREEN if p > 0 else RED) for p, t in out]
        inflicted = g.wildcard(fid, receiving=False)
        if inflicted:
            rows.append((f"{inflicted * 100:+.0f} % à chacun de ses voisins", GREEN if inflicted > 0 else RED))
        probe = {"b": fam, "lvl": 1, "t": FORMS[fid]["tier"]}
        if g.aura(probe):
            rows.append((f"+{g.aura(probe) * 100:g} % à toute la barre", INFO))
        if g.copy_part(probe):
            rows.append((f"copie {g.copy_part(probe) * 100:g} % de ses voisins", INFO))
        return rows

    def show_guide(self):
        if self.guide:
            self.close_guide()
            return
        self.tip_hide()
        s = self.scale
        f = lambda px, bold=False: (UIB if bold else UI, -round(px * s))
        t = self.guide = tk.Toplevel(self.root)
        t.overrideredirect(True)
        t.attributes("-topmost", True)
        t.configure(bg=BORDER)
        t._lock = True
        body = tk.Frame(t, bg=BG, padx=round(16 * s), pady=round(12 * s))
        body.pack(padx=1, pady=1)
        head = tk.Frame(body, bg=BG)
        head.pack(fill="x")
        tk.Label(head, text="📖 Guide des voisins", font=f(17, True), fg=FG, bg=BG).pack(side="left")
        close = tk.Label(head, text="✕", font=f(15), fg=MUTED, bg=BG, cursor="hand2")
        close.pack(side="right")
        close.bind("<Button-1>", lambda e: self.close_guide())
        tk.Label(body, text="Ce que chaque bâtiment reçoit de ses voisins directs (à gauche et à droite). "
                            "Les effets s'additionnent.", font=f(12), fg=FG, bg=BG, justify="left") \
            .pack(anchor="w", pady=(round(4 * s), round(6 * s)))
        legend = tk.Frame(body, bg=BG)
        legend.pack(anchor="w")
        tk.Label(legend, text="Sur la barre :", font=f(10, True), fg=MUTED, bg=BG).pack(side="left",
                                                                                       padx=(0, round(6 * s)))
        for text, color in (("━  bonus", GREEN), ("━  malus", RED), ("━  l'un gagne, l'autre perd", AMBER),
                            ("▼  bâtiment gêné", CORAL), ("+ %  toute la barre", INFO)):
            Pill(legend, s, color, text).pack(side="left", padx=(0, round(4 * s)))
        notes = [f"★ Formes évoluées découvertes : {len(self.g.forms_seen)}/{len(FORMS) - len(BUILDINGS)}"
                 " (elles apparaissent ici une fois vues)"]
        if self.g.biome != "plains":
            b = self.g.biome_data()
            notes.append(f"Biome {b['icon']} {b['name']} compris dans les valeurs")
        if self.g.equipped:
            notes.append("Cartes équipées comprises : "
                         + ", ".join(f"{CMAP[c]['icon']} {CMAP[c]['name']}" for c in self.g.equipped))
        tk.Label(body, text="\n".join(notes), font=f(10), fg=MUTED, bg=BG, justify="left") \
            .pack(anchor="w", pady=(round(6 * s), round(8 * s)))
        grid = tk.Frame(body, bg=BG)
        grid.pack(fill="x")
        rows = []
        for b in BUILDINGS:
            rows.append(b["id"])
            rows += [e["id"] for e in EVOLUTIONS.get(b["id"], []) if e["id"] in self.g.forms_seen]
        for r, fid in enumerate(rows):
            b = FORMS[fid]
            pady = round(2 * s)
            if b["tier"]:       # forme évoluée découverte : sous sa famille, en retrait
                tk.Label(grid, text=b["icon"], font=(EMOJI, -round(14 * s)), fg="white", bg=b["color"],
                         width=2).grid(row=r, column=0, padx=(round(14 * s), round(8 * s)), pady=pady, sticky="e")
                tk.Label(grid, text="★" * b["tier"] + " " + b["name"], font=f(12, True), fg=VIOLET, bg=BG) \
                    .grid(row=r, column=1, sticky="w", padx=(0, round(12 * s)))
                eff = tk.Frame(grid, bg=BG)
                eff.grid(row=r, column=2, sticky="w")
                for k, (text, color) in enumerate(self.guide_effects(fid)):
                    if k:
                        tk.Label(eff, text="·", font=f(11), fg=MUTED, bg=BG).pack(side="left", padx=round(4 * s))
                    tk.Label(eff, text=text, font=f(11), fg=color, bg=BG).pack(side="left")
                continue
            if not self.g.building_unlocked(b["id"]):
                tk.Label(grid, text="🔒", font=(EMOJI, -round(16 * s)), fg=MUTED, bg=BG) \
                    .grid(row=r, column=0, padx=(0, round(8 * s)), pady=pady)
                tk.Label(grid, text="???", font=f(13, True), fg=MUTED, bg=BG).grid(row=r, column=1, sticky="w")
                tk.Label(grid, text=f"Transcendance n°{BMAP[fid]['transcend']}", font=f(12), fg=MUTED, bg=BG) \
                    .grid(row=r, column=2, sticky="w")
                continue
            tk.Label(grid, text=b["icon"], font=(EMOJI, -round(16 * s)), fg="white", bg=b["color"],
                     width=2).grid(row=r, column=0, padx=(0, round(8 * s)), pady=pady)
            tk.Label(grid, text=b["name"], font=f(13, True), fg=FG, bg=BG) \
                .grid(row=r, column=1, sticky="w", padx=(0, round(12 * s)))
            eff = tk.Frame(grid, bg=BG)
            eff.grid(row=r, column=2, sticky="w")
            for k, (text, color) in enumerate(self.guide_effects(b["id"])):
                if k:
                    tk.Label(eff, text="·", font=f(12), fg=MUTED, bg=BG).pack(side="left", padx=round(4 * s))
                tk.Label(eff, text=text, font=f(12), fg=color, bg=BG).pack(side="left")
        self.place_popup(t, self.slots_frame)
        set_topmost(t)
        self.fade_in(t, dy=18, duration=0.26)

    def close_guide(self):
        if self.guide:
            win, self.guide = self.guide, None
            if self.hidden:
                win.destroy()
            else:
                self.fade_out(win, dy=14, duration=0.18)

    def close_panel(self):
        if self.panel:
            win = self.panel.win
            self.panel = None
            if self.hidden:
                win.destroy()
            else:
                self.fade_out(win, dy=14, duration=0.18)
            self.refresh_ui()

    def do_rebirth(self, biome="plains"):
        gain = self.g.rebirth(biome)
        if gain:
            self.g.auto["biome"] = biome     # le Comptable reprendra ce choix
            self.flash.clear()
            self.after_change(rebuild=True)
            self.cascade_in()
            self.backup("renaissance")
            b = self.g.biome_data()
            chests = Game.chests_for_rebirth(gain)
            extra = [f"+{chests} coffre{'s' if chests > 1 else ''} 🎁"] if chests else []
            if self.g.feature("biomes"):
                extra.append(f"biome {b['icon']} {b['name']}")
            self.toast(f"✨  Renaissance n°{self.g.rebirths} : +{fmt(gain)} ⭐\n"
                       + (" · ".join(extra) or "Tes étoiles augmentent tous tes revenus."), 6000, STAR)

    def do_transcend(self):
        g = self.g
        unlocked_before = {b["id"] for b in BUILDINGS if g.building_unlocked(b["id"])}
        gain = g.transcend()
        if gain:
            self.flash.clear()
            self.after_change(rebuild=True)
            self.cascade_in()
            self.backup("transcendance")
            new = [b for b in BUILDINGS if g.building_unlocked(b["id"]) and b["id"] not in unlocked_before]
            extra = "".join(f" · {b['icon']} {b['name']} débloqué" for b in new)
            self.toast(f"🌌  Transcendance n°{g.transcendences} : +{fmt(gain)} ◆\n+{CHESTS_PER_TRANSCEND} coffres 🎁"
                       f"{extra}", 8000, VIOLET)

    def reset_position(self):
        self.tb = taskbar_rect()
        self.place_window(None)
        self.save()

    def toggle_startup(self):
        try:
            if self.startup_var.get():
                pyw = os.path.join(os.path.dirname(sys.executable), "pythonw.exe")
                if not os.path.exists(pyw):
                    pyw = sys.executable
                script = LAUNCHER
                q = lambda p: p.replace("'", "''")
                ps = (f"$s=(New-Object -ComObject WScript.Shell).CreateShortcut('{q(STARTUP_LNK)}');"
                      f"$s.TargetPath='{q(pyw)}';$s.Arguments='\"{q(script)}\"';"
                      f"$s.WorkingDirectory='{q(os.path.dirname(script))}';$s.Save()")
                subprocess.run(["powershell", "-NoProfile", "-Command", ps], creationflags=0x08000000,
                               timeout=15)
                self.toast("🚀  Lancement au démarrage activé\nTaskbar Tycoon s'ouvrira avec Windows.", 4000, GREEN)
            elif os.path.exists(STARTUP_LNK):
                os.remove(STARTUP_LNK)
                self.toast("🚀  Lancement au démarrage désactivé", 4000, FG)
        except Exception as ex:
            self.toast(f"⚠  Impossible de changer le lancement au démarrage\n{ex}", 5000, RED)

    def hard_reset(self):
        if messagebox.askyesno("Taskbar Tycoon",
                               "Effacer TOUTE la progression (y compris les étoiles) ?", parent=self.root):
            self.g.wipe()
            self.close_panel()
            self.after_change(rebuild=True)
            self.save()

    # ----- déplacement -----
    def drag_start(self, e):
        self.tip_hide()
        self.drag = (e.x_root - self.root.winfo_x(), e.y_root - self.root.winfo_y())

    def drag_move(self, e):
        if not self.drag:
            return
        x, y = e.x_root - self.drag[0], e.y_root - self.drag[1]
        tb = self.tb
        if tb and (tb[2] - tb[0]) > (tb[3] - tb[1]):
            snap_y = tb[3] - self.H
            if abs(y - snap_y) < round(18 * self.scale):
                y = snap_y
        self.root.geometry(f"+{x}+{y}")
        if self.panel:
            self.panel.refresh()

    def drag_end(self, e):
        self.drag = None
        self.saved_pos = (self.root.winfo_x(), self.root.winfo_y())
        self.save()

    # ----- boucles -----
    def tick(self):
        now = time.time()
        dt = now - self.t_last
        self.t_last = now
        if dt > 15:      # PC en veille : on compte comme du hors-ligne
            self.g.offline(dt)
        elif dt > 0:
            self.g.advance(dt)
            if not self.hidden:
                self.g.tick_coin(dt)
        self.root.after(100, self.tick)

    def refresh_loop(self):
        if not self.hidden:
            self.refresh_ui()
        self.root.after(400, self.refresh_loop)

    def watch_loop(self):
        try:
            fs = foreground_is_fullscreen(int(self.root.wm_frame(), 16))
        except Exception:
            fs = False
        if fs and not self.hidden:
            self.hidden = True
            self.tip_hide()
            self.close_picker()
            self.close_panel()
            self.close_guide()
            self.root.withdraw()
        elif not fs and self.hidden:
            self.hidden = False
            self.root.deiconify()
        if not self.hidden and not self.menu_open and not self.drag:
            set_topmost(self.root)
            if self.panel:
                set_topmost(self.panel.win)
            if self.guide:
                set_topmost(self.guide)
        self.root.after(700, self.watch_loop)

    def autosave_loop(self):
        self.save()
        if time.time() - self._last_backup > 3600:     # une copie de secours par heure de jeu
            self.backup("auto")
        self.root.after(10000, self.autosave_loop)

    # ----- sauvegarde -----
    def save_data(self):
        data = self.g.to_dict()
        data.update(pos=self.saved_pos, last_seen=time.time(), settings=self.settings)
        return data

    def save(self):
        try:
            savefile.write_save(self.save_data())
        except Exception:
            self.on_error(*sys.exc_info())

    def load(self):
        data = savefile.load_save()
        if not data:
            return None
        self.g.from_dict(data)
        self.saved_pos = data.get("pos")
        self.settings.update({k: v for k, v in (data.get("settings") or {}).items()
                              if k in ("anim", "stats_open")})
        return data.get("last_seen")

    def on_error(self, *args):
        import traceback
        try:
            os.makedirs(savefile.save_dir(), exist_ok=True)
            with open(os.path.join(savefile.save_dir(), "errors.log"), "a", encoding="utf-8") as f:
                f.write(time.strftime("%Y-%m-%d %H:%M:%S ") + "".join(traceback.format_exception(*args)) + "\n")
        except Exception:
            pass

    def quit(self):
        self.save()
        self.root.destroy()

    def run(self):
        self.root.mainloop()


def main():
    mutex = single_instance()
    if mutex is None:
        return
    App().run()
