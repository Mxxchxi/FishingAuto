import unittest

from controls import MinigameControl, adaptive_deadband
from settings import DEFAULT


class MinigameControlTests(unittest.TestCase):
    def setUp(self):
        self.control = MinigameControl()
        self.cfg = dict(DEFAULT, deadband=5, prediction=.5, velocity_smoothing=0, fps=120)

    def test_short_bar_has_smaller_deadband(self):
        self.assertEqual(adaptive_deadband(5, 90), 5)
        self.assertEqual(adaptive_deadband(5, 45), 2.5)
        self.assertEqual(adaptive_deadband(5, 26), 1.5)
        self.assertEqual(adaptive_deadband(.5, 26), .5)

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
