"""Regression tests run on a synthetic form. No scan or workbook is required."""
import unittest

import numpy as np

from display_form import DisplayForm
from fitting import SIDES, ellipse_length
from thigh import Thigh, hip_surface, reference_form


class ClothingNeutralSizing(unittest.TestCase):
    def setUp(self):
        self.f = DisplayForm()
        knee = self.f.mm["knee_height_left"]
        # Include a deliberately exaggerated costume flare well above the knee.
        self.f.raw = np.array([[x, 35., knee+h] for x in (40., 260., -245.)
                               for h in (-10., 225., 490.)])

    def test_stations_match_tape_before_allowance(self):
        for sign in SIDES:
            q = Thigh(self.f, sign)
            for high, frac in [(False, q.station_low), (True, q.station_high)]:
                for shell in (False, True):
                    _, a, b, _, _ = q.section(frac*q.length, shell)
                    delta = q.ease if shell else 0
                    loop = (q.flexed if shell else q.standing) if high else q.lower
                    self.assertAlmostEqual(ellipse_length(2*(a-delta), 2*(b-delta)), loop, places=8)

    def test_changed_shorts_do_not_change_shell_or_hip(self):
        def profile(sign):
            q = Thigh(self.f, sign)
            u, v = np.meshgrid(np.linspace(-30,130,8), np.linspace(-150,-75,8))
            return np.r_[np.ravel(q.rows(50, q.length-69)),
                         hip_surface(self.f, sign)(u.ravel(), v.ravel(), np.full(u.size, 7.)).ravel()]
        old = {s:profile(s) for s in SIDES}
        self.f.raw[1::3, :2] *= 1.8
        for s in SIDES:
            np.testing.assert_array_equal(old[s], profile(s))

    def test_correction_preserves_source_and_extremities(self):
        raw = self.f.raw.copy()
        working = reference_form(self.f)
        np.testing.assert_array_equal(raw, self.f.raw)
        np.testing.assert_array_equal(raw[::3], working[::3])
        np.testing.assert_array_equal(raw[2::3], working[2::3])
        np.testing.assert_array_equal(raw[:, 2], working[:, 2])
        for i in (4, 7):
            self.assertLess(abs(working[i, 0]), abs(raw[i, 0]))

    def test_larger_seated_loop_changes_shell_only(self):
        sign = 1
        q = Thigh(self.f, sign)
        self.f.mm["seated_thigh_"+SIDES[sign]] = q.flexed + 80
        trial = Thigh(self.f, sign)
        tip = q.station_high*q.length
        np.testing.assert_array_equal(q.section(tip), trial.section(tip))
        self.assertGreater(trial.section(tip, True)[1], q.section(tip, True)[1])


if __name__ == "__main__":
    unittest.main()
