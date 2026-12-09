import unittest

from team_balancer.ladder import DIVISION_TABLE, ApexCutoffs, Rank, score_rank


class LadderTests(unittest.TestCase):
    def test_scale_endpoints(self):
        self.assertAlmostEqual(score_rank(Rank("Iron", "IV", 0)), 0.0)
        self.assertAlmostEqual(DIVISION_TABLE[-1].score_top, 60.0)
        self.assertAlmostEqual(score_rank(Rank("Master", lp=0)), 60.0)

    def test_divisions_are_contiguous_and_increasing(self):
        for lower, upper in zip(DIVISION_TABLE, DIVISION_TABLE[1:]):
            self.assertAlmostEqual(lower.score_top, upper.score_bottom)
            self.assertGreater(upper.score_top, lower.score_top)

    def test_lp_moves_score_within_division(self):
        low, mid, high = (score_rank(Rank("Gold", "II", lp)) for lp in (0, 50, 99))
        self.assertLess(low, mid)
        self.assertLess(mid, high)
        self.assertAlmostEqual(score_rank(Rank("Gold", "II")), mid)   # blank LP = halfway
        self.assertLess(score_rank(Rank("Diamond", "I", 99)), 60)
        self.assertGreater(score_rank(Rank("Diamond", "I", 99)), 59.9)

    def test_apex_ranges_follow_cutoffs(self):
        cuts = ApexCutoffs(grandmaster=1000, challenger=1500)
        self.assertAlmostEqual(score_rank(Rank("Grandmaster", lp=1000), cuts), 70)
        self.assertAlmostEqual(score_rank(Rank("Challenger", lp=1500), cuts), 80)
        self.assertAlmostEqual(score_rank(Rank("Challenger", lp=2000), cuts), 95)
        self.assertAlmostEqual(score_rank(Rank("Challenger", lp=9999), cuts), 95)    # clamped
        self.assertAlmostEqual(score_rank(Rank("Grandmaster", lp=200), cuts), 70)    # clamped up

    def test_invalid_ranks(self):
        for bad in (lambda: Rank("Gold"), lambda: Rank("Gold", "V"), lambda: Rank("Master", "II"),
                    lambda: Rank("Gold", "II", 100), lambda: Rank("Gold", "II", -1), lambda: Rank("Wood", "I"),
                    lambda: ApexCutoffs(1500, 1000)):
            with self.assertRaises(ValueError):
                bad()


if __name__ == "__main__":
    unittest.main()
