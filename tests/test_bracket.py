import random
import unittest

from bot.services.bracket import decide, make_pairs, normalize_username, parse_usernames, stage_title


class BracketTest(unittest.TestCase):
    def test_normalize(self):
        self.assertEqual(normalize_username("@Alpha_1"), "Alpha_1")
        self.assertEqual(normalize_username("https://t.me/durov"), "durov")
        for bad in ("@1abc", "ab", "a" * 33, "bad__name", "name_", "кирилл"):
            self.assertIsNone(normalize_username(bad), bad)

    def test_parse_dedup(self):
        good, bad = parse_usernames("@alpha, @Alpha\nbeta;  gamma1 x")
        self.assertEqual(good, ["alpha", "beta", "gamma1"])
        self.assertEqual(bad, ["x"])

    def test_pairs_with_bye(self):
        pairs = make_pairs(["a", "b", "c", "d", "e"], shuffle=False)
        self.assertEqual(pairs, [("a", "b"), ("c", "d"), ("e", None)])
        shuffled = make_pairs(list("abcdefgh"), shuffle=True, rng=random.Random(1))
        self.assertEqual(sorted(x for p in shuffled for x in p), list("abcdefgh"))

    def test_decide(self):
        self.assertEqual(decide("a", "b", 3, 1), ("a", False))
        self.assertEqual(decide("a", "b", 0, 2), ("b", False))
        winner, lot = decide("a", "b", 2, 2, random.Random(0))
        self.assertTrue(lot)
        self.assertIn(winner, ("a", "b"))

    def test_full_bracket_reaches_one_winner(self):
        for n in range(2, 40):
            players, stages = [f"p{i}" for i in range(n)], 0
            while len(players) > 1:
                stages += 1
                players = [a for a, _ in make_pairs(players, shuffle=stages == 1)]
            self.assertEqual(len(players), 1)

    def test_titles(self):
        self.assertEqual(stage_title(2, 3), "Финал")
        self.assertEqual(stage_title(3, 2), "Полуфинал")
        self.assertEqual(stage_title(16, 1), "Этап 1")


if __name__ == "__main__":
    unittest.main()
