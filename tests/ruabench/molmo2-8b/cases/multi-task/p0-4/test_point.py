import unittest
import numpy as np
from molmo_point import point, select, intercept


class PointTest(unittest.TestCase):
    def test_map(self):
        for x, y in [(0, 0), (500, 500), (221, 810), (1000, 1000)]:
            px, py = point(f'<points coords="1 1 {x:03d} {y:03d}"/>', (17, 12, 417, 112))
            self.assertLessEqual(abs(px - 17 - x*.4), 1)
            self.assertLessEqual(abs(py - 12 - y*.1), 1)
        for coords in ("", "1 1 500 600 2 400 300", "1 1 000 1001", "1 1 -100 000"):
            self.assertIsNone(point(f'<points coords="{coords}"/>', (0,0,100,100)))

    def test_swap(self):
        d = np.ones((4, 8))
        a, b = np.indices(d.shape)[1] < 4, np.indices(d.shape)[1] >= 4
        self.assertEqual(select((1,2), [a,b], d), 0)
        self.assertEqual(select((6,2), [a,b], d), 1)
        self.assertIsNone(select((1,2), [a,a], d))
        for bad in [0, -1, np.inf, np.nan]:
            d[2,1] = bad
            self.assertIsNone(select((1,2), [a,b], d))

    def test_age(self):
        self.assertIsNone(intercept(0, 2.1, (-.2,.1)))
        self.assertIsNone(intercept(.095, .5, (-.2,.1)))
        self.assertAlmostEqual(intercept(0, .5, (-.2,.1)), .011)


if __name__ == "__main__":
    unittest.main()
