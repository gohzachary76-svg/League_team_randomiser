import random
import unittest
from collections import Counter

from team_balancer.balancer import Player, greedy_pairing_seed, team_swap, total

LOBBY = [Player(n, s) for n, s in [("Aatrox", 95), ("Braum", 88), ("Caitlyn", 82), ("Diana", 76),
                                   ("Ezreal", 70), ("Fiora", 65), ("Garen", 58), ("Heimerdinger", 50),
                                   ("Irelia", 44), ("Jinx", 38)]]


class GreedySeedTests(unittest.TestCase):
    def test_needs_even_lobby(self):
        with self.assertRaises(ValueError):
            greedy_pairing_seed(LOBBY[:9])

    def test_splits_everyone_into_equal_halves(self):
        a, b = greedy_pairing_seed(LOBBY)
        self.assertEqual(len(a), len(b))
        self.assertEqual(Counter(a + b), Counter(LOBBY))

    def test_known_result(self):
        a, b = greedy_pairing_seed(LOBBY)
        self.assertEqual((total(a), total(b)), (332, 334))


class SwapWalkTests(unittest.TestCase):
    def test_keeps_players_and_team_sizes(self):
        a, b = greedy_pairing_seed(LOBBY)
        new_a, new_b = team_swap(a, b, 50, 500, random.Random(0))
        self.assertEqual(len(new_a), len(a))
        self.assertEqual(Counter(new_a + new_b), Counter(LOBBY))

    def test_does_not_modify_the_seed(self):
        a, b = greedy_pairing_seed(LOBBY)
        before = (list(a), list(b))
        team_swap(a, b, 50, 500, random.Random(0))
        self.assertEqual((a, b), before)

    def test_result_within_epsilon_once_any_swap_is_kept(self):
        a, b = greedy_pairing_seed(LOBBY)
        for seed in range(20):
            new_a, new_b = team_swap(a, b, 10, 200, random.Random(seed))
            diff = abs(total(new_a) - total(new_b))
            self.assertLessEqual(diff, max(10, abs(total(a) - total(b))))

    def test_same_seed_same_result(self):
        a, b = greedy_pairing_seed(LOBBY)
        self.assertEqual(team_swap(a, b, 50, 500, random.Random(7)), team_swap(a, b, 50, 500, random.Random(7)))


if __name__ == "__main__":
    unittest.main()
