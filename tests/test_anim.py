"""Tests du moteur d'animation.  Lancer : python -m unittest discover tests"""
import os
import sys
import unittest

sys.path.insert(0, os.path.dirname(os.path.dirname(os.path.abspath(__file__))))

from tycoon import anim  # noqa: E402


class FakeClock:
    def __init__(self):
        self.t = 0.0

    def __call__(self):
        return self.t


class EasingTests(unittest.TestCase):
    def test_curves_start_and_end(self):
        for ease in (anim.linear, anim.ease_out_cubic, anim.ease_in_out_cubic, anim.ease_out_back,
                     anim.ease_out_quint):
            self.assertAlmostEqual(ease(0.0), 0.0, places=9)
            self.assertAlmostEqual(ease(1.0), 1.0, places=9)

    def test_back_overshoots(self):
        self.assertGreater(max(anim.ease_out_back(p / 100) for p in range(101)), 1.0)

    def test_lerp_color(self):
        self.assertEqual(anim.lerp_color("#000000", "#ffffff", 0.5), "#808080")
        self.assertEqual(anim.lerp_color("#102030", "#102030", 0.7), "#102030")
        self.assertEqual(anim.lerp_color("#000000", "#ffffff", 2), "#ffffff")

    def test_smooth_towards_is_frame_rate_independent(self):
        a = 0.0
        for _ in range(10):
            a = anim.smooth_towards(a, 100, 0.01)
        b = anim.smooth_towards(0.0, 100, 0.1)
        self.assertAlmostEqual(a, b, places=6)

    def test_wave_range(self):
        values = [anim.wave(2.0, now=t / 10) for t in range(40)]
        self.assertAlmostEqual(min(values), 0.0, places=6)
        self.assertAlmostEqual(max(values), 1.0, places=6)


class AnimatorTests(unittest.TestCase):
    def setUp(self):
        self.clock = FakeClock()
        self.a = anim.Animator(clock=self.clock)
        self.seen = []

    def test_tween_progresses_then_finishes(self):
        done = []
        self.a.tween("x", 1.0, self.seen.append, ease=anim.linear, on_done=lambda: done.append(1))
        self.clock.t = 0.5
        self.a.tick()
        self.clock.t = 2.0
        self.a.tick()
        self.assertEqual(self.seen, [0.5, 1.0])
        self.assertEqual(done, [1])
        self.assertFalse(self.a.active())

    def test_same_key_replaces(self):
        first, second = [], []
        self.a.tween("hover", 1.0, first.append, ease=anim.linear)
        self.a.tween("hover", 1.0, second.append, ease=anim.linear)
        self.clock.t = 1.0
        self.a.tick()
        self.assertEqual((first, second), ([], [1.0]))

    def test_delay(self):
        self.a.tween("d", 1.0, self.seen.append, ease=anim.linear, delay=0.5)
        self.clock.t = 0.4
        self.a.tick()
        self.assertEqual(self.seen, [])
        self.clock.t = 1.0
        self.a.tick()
        self.assertEqual(self.seen, [0.5])

    def test_disabled_jumps_to_the_end(self):
        self.a.enabled = False
        done = []
        self.a.tween("x", 5.0, self.seen.append, on_done=lambda: done.append(1))
        self.assertEqual((self.seen, done), ([1.0], [1]))
        self.assertFalse(self.a.active())

    def test_errors_cancel_the_tween(self):
        def boom(p):
            raise RuntimeError("fenêtre détruite")
        self.a.tween("x", 1.0, boom)
        self.clock.t = 0.5
        self.a.tick()
        self.assertFalse(self.a.active())

    def test_on_done_can_start_a_new_tween(self):
        self.a.tween("chain", 1.0, lambda p: None,
                     on_done=lambda: self.a.tween("chain", 1.0, self.seen.append, ease=anim.linear))
        self.clock.t = 1.0
        self.a.tick()
        self.assertTrue(self.a.running("chain"))
        self.clock.t = 2.0
        self.a.tick()
        self.assertEqual(self.seen, [1.0])

    def test_finish_all(self):
        self.a.tween("a", 1.0, self.seen.append)
        self.a.tween("b", 1.0, self.seen.append)
        self.a.finish_all()
        self.assertEqual(self.seen, [1.0, 1.0])


if __name__ == "__main__":
    unittest.main()
