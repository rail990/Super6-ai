import unittest
from super6 import odds_model as om

class OddsModelTest(unittest.TestCase):
    def test_fit_reproduces_market(self):
        lh, la, (pH, pD, pA, pO) = om.fit_rates([1.60, 4.10, 5.50], [1.85, 1.95])
        H, D, A, O = om.summary(om.score_matrix(lh, la))
        self.assertAlmostEqual(H, pH, delta=0.01)
        self.assertAlmostEqual(A, pA, delta=0.01)
        self.assertAlmostEqual(O, pO, delta=0.01)

    def test_pick_round_runs(self):
        fx = [{"home": "A", "away": "B", "odds": [2.0, 3.5, 3.8], "ou25": [1.9, 1.9]}] * 6
        rows, picks, ep, p13 = om.pick_round(fx)
        self.assertEqual(len(picks), 6)
        self.assertTrue(4 < ep < 12 and 0 < p13 < 1)

class FallbackTest(unittest.TestCase):
    def test_no_ou_fallback(self):
        r = om.fixture_options({"home": "A", "away": "B", "odds": [1.8, 3.8, 4.5], "league": "EPL"})
        self.assertAlmostEqual(sum(r["rates"]), 2.85, delta=0.05)

if __name__ == "__main__":
    unittest.main()
