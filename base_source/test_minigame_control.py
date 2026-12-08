import unittest

from controls import MinigameControl, adaptive_deadband, distance_gain
from settings import DEFAULT


class MinigameControlTests(unittest.TestCase):
    def setUp(self):
        self.control = MinigameControl()
        self.cfg = dict(DEFAULT, deadband=5, prediction=.5, velocity_smoothing=0, fps=120, control_strength=1, distance_response=1)

    def test_short_bar_has_smaller_deadband(self):
        self.assertEqual(adaptive_deadband(5, 90), 5)
        self.assertEqual(adaptive_deadband(5, 45), 2.5)
        self.assertEqual(adaptive_deadband(5, 26), 1.5)
        self.assertEqual(adaptive_deadband(.5, 26), .5)

    def test_gain_uses_distance_beyond_deadband_and_preserves_symmetry(self):
        self.assertEqual(distance_gain(5, 5, 90), .75)
        self.assertLess(distance_gain(15, 5, 90), distance_gain(40, 5, 90))
        self.assertLess(distance_gain(15, 10, 90), distance_gain(15, 5, 90))
        self.assertEqual(distance_gain(40, 5, 90), distance_gain(-40, 5, 90))
        self.assertEqual(distance_gain(100, 5, 90), 1.25)

    def test_same_upward_motion_brakes_near_fish_but_holds_for_distant_fish(self):
        for fish, expected in ((350, False), (320, True)):
            with self.subTest(fish=fish):
                control = MinigameControl()
                self.assertTrue(control.step((320, 410), fish, 1, self.cfg)[2])
                self.assertEqual(control.step((318, 408), fish, 1.02, self.cfg)[2], expected)

    def test_distance_response_changes_control_with_same_fish_position(self):
        for response, expected in ((0.0, True), (1.0, True), (2.0, False)):
            with self.subTest(response=response):
                cfg = dict(self.cfg, distance_response=response)
                self.assertEqual(MinigameControl().step((320, 410), 358, 1, cfg)[2], expected)

    def test_rejects_single_jump_and_accepts_repeated_change(self):
        start = (320, 410)
        jumped = (440, 480)
        self.assertEqual(self.control.step(start, 350, 1, self.cfg)[0], start)
        self.assertEqual(self.control.step(jumped, 350, 1.01, self.cfg), (None, 5, False))
        self.assertEqual(self.control.step(start, 350, 1.02, self.cfg)[0], start)
        self.assertIsNone(self.control.step(jumped, 450, 1.03, self.cfg)[0])
        self.assertEqual(self.control.step(jumped, 450, 1.04, self.cfg)[0], jumped)
        self.assertEqual(self.control.bar_speed, 0)
        self.assertEqual(self.control.fish_speed, 0)

    def test_tracks_fish_and_bar_motion_independently(self):
        self.control.step((320, 360), 330, 1, self.cfg)
        self.assertFalse(self.control.step((310, 350), 330, 1.01, self.cfg)[2])
        self.assertAlmostEqual(self.control.bar_speed, -1000)
        self.assertEqual(self.control.fish_speed, 0)
        self.assertTrue(self.control.step((310, 350), 320, 1.02, self.cfg)[2])
        self.assertEqual(self.control.bar_speed, 0)
        self.assertAlmostEqual(self.control.fish_speed, -1000)

    def test_missing_measurement_releases_input_and_resets_prediction(self):
        self.assertTrue(self.control.step((320, 410), 350, 1, self.cfg)[2])
        self.assertFalse(self.control.step((320, 410), None, 1.01, self.cfg)[2])
        self.assertFalse(self.control.step(None, 350, 1.02, self.cfg)[2])
        self.control.step((450, 490), 470, 1.03, self.cfg)
        self.assertEqual((self.control.bar_speed, self.control.fish_speed), (0, 0))
