import json
import tempfile
import unittest
from pathlib import Path

from team_balancer.ladder import Rank
from team_balancer.players import PlayerSpec, parse_line, parse_rating
from team_balancer.store import PlayerBook


class ParseRatingTests(unittest.TestCase):
    def test_ranks(self):
        cases = {
            "Gold II 45": Rank("Gold", "II", 45),
            "gold2 45lp": Rank("Gold", "II", 45),
            "plat 4": Rank("Platinum", "IV", None),
            "Emerald iv 12 LP": Rank("Emerald", "IV", 12),
            "master 300": Rank("Master", None, 300),
            "GM": Rank("Grandmaster", None, None),
        }
        for text, expected in cases.items():
            with self.subTest(text=text):
                self.assertEqual(parse_rating(text), expected)

    def test_custom_scores(self):
        self.assertEqual(parse_rating("custom 52.5"), 52.5)
        self.assertEqual(parse_rating("40"), 40.0)

    def test_errors(self):
        for text in ("gold", "gold 5", "master II", "gold II 120", "wood 3", "gold II 45 12", "custom", ""):
            with self.subTest(text=text), self.assertRaises(ValueError):
                parse_rating(text)


class ParseLineTests(unittest.TestCase):
    def test_name_with_rank_keeps_hash_and_spaces(self):
        spec = parse_line("tak chlo#CEC, Gold I 2")
        self.assertEqual(spec, PlayerSpec("tak chlo#CEC", rank=Rank("Gold", "I", 2)))

    def test_custom_out_of_range(self):
        with self.assertRaises(ValueError):
            parse_line("Someone, custom 150")

    def test_bare_name_uses_lookup(self):
        book = PlayerBook()
        self.assertEqual(parse_line("player a", book.get).custom, 49.5)
        with self.assertRaises(ValueError):
            parse_line("Nobody", book.get)


class PlayerBookTests(unittest.TestCase):
    def test_round_trip_and_presets_not_duplicated(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "players.json"
            book = PlayerBook(path)
            new = PlayerSpec("Zed#1", rank=Rank("Silver", "I", 10))
            book.remember([new, book.get("Player A")])
            book.save()
            self.assertEqual(list(json.loads(path.read_text())), ["zed#1"])
            self.assertEqual(PlayerBook(path).get("ZED#1"), new)

    def test_corrupt_file_is_ignored(self):
        with tempfile.TemporaryDirectory() as d:
            path = Path(d) / "players.json"
            path.write_text("{not json")
            self.assertIsNone(PlayerBook(path).get("anyone"))


if __name__ == "__main__":
    unittest.main()
