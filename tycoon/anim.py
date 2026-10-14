"""Petit moteur d'animation : courbes d'accélération, interpolations et « tweens ».

Un tween appelle fn(p) à chaque image avec p qui va de 0 à 1 selon une courbe (ease).
Les tweens sont nommés : en relancer un du même nom remplace l'ancien (ex. survol d'une tuile).
Quand les animations sont coupées (option « Animations »), fn(1) est appelé tout de suite.
"""
import math
import time


# ----- courbes (p de 0 à 1 -> 0 à 1, sauf ease_out_back qui dépasse un peu) -----
def linear(p):
    return p


def ease_out_cubic(p):
    return 1 - (1 - p) ** 3


def ease_in_out_cubic(p):
    return 4 * p ** 3 if p < 0.5 else 1 - (-2 * p + 2) ** 3 / 2


def ease_out_back(p, overshoot=1.70158):
    c3 = overshoot + 1
    return 1 + c3 * (p - 1) ** 3 + overshoot * (p - 1) ** 2


def ease_out_quint(p):
    return 1 - (1 - p) ** 5


# ----- interpolations -----
def lerp(a, b, t):
    return a + (b - a) * t


def lerp_color(c1, c2, t):
    """Mélange de deux couleurs "#rrggbb"."""
    t = max(0.0, min(1.0, t))
    a = [int(c1[i:i + 2], 16) for i in (1, 3, 5)]
    b = [int(c2[i:i + 2], 16) for i in (1, 3, 5)]
    return "#%02x%02x%02x" % tuple(round(x + (y - x) * t) for x, y in zip(a, b))


def wave(period, now=None, phase=0.0):
    """Oscillation douce de 0 à 1 (pour les lueurs qui respirent)."""
    now = time.perf_counter() if now is None else now
    return 0.5 - 0.5 * math.cos(2 * math.pi * (now / period + phase))


def smooth_towards(current, target, dt, speed=10.0):
    """Rapproche current de target de façon exponentielle (indépendant du nombre d'images)."""
    return target + (current - target) * math.exp(-speed * dt)


class Tween:
    __slots__ = ("start", "duration", "fn", "ease", "on_done")

    def __init__(self, start, duration, fn, ease, on_done):
        self.start, self.duration, self.fn, self.ease, self.on_done = start, duration, fn, ease, on_done


class Animator:
    def __init__(self, clock=time.perf_counter):
        self.clock = clock
        self.tweens = {}
        self.enabled = True

    def tween(self, key, duration, fn, ease=ease_out_cubic, delay=0.0, on_done=None):
        """Lance (ou remplace) l'animation `key`."""
        if not self.enabled or duration <= 0:
            self.tweens.pop(key, None)
            fn(1.0)
            if on_done:
                on_done()
            return
        self.tweens[key] = Tween(self.clock() + delay, duration, fn, ease, on_done)

    def cancel(self, key, finish=False):
        tw = self.tweens.pop(key, None)
        if tw and finish:
            tw.fn(1.0)
            if tw.on_done:
                tw.on_done()

    def running(self, key):
        return key in self.tweens

    def active(self):
        return bool(self.tweens)

    def tick(self, now=None):
        now = self.clock() if now is None else now
        for key, tw in list(self.tweens.items()):
            if now < tw.start:
                continue
            p = min(1.0, (now - tw.start) / tw.duration)
            try:
                tw.fn(tw.ease(p))
            except Exception:           # une fenêtre fermée en cours d'animation : on abandonne
                self.tweens.pop(key, None)
                continue
            if p >= 1.0 and self.tweens.get(key) is tw:
                del self.tweens[key]
                if tw.on_done:
                    tw.on_done()

    def finish_all(self):
        for key in list(self.tweens):
            self.cancel(key, finish=True)
