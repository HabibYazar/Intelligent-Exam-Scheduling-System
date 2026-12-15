import unittest
from optimizer.conflicts import conflict_pairs


class ConflictTests(unittest.TestCase):
    def test_double_major(self):
        self.assertEqual(
            conflict_pairs([("A", "P1"), ("B", "P1")],
                           [("A", "OS"), ("B", "QE")]),
            {("OS", "QE")})

    def test_distinct_people(self):
        self.assertEqual(
            conflict_pairs([("A", "P1"), ("B", "P2")],
                           [("A", "OS"), ("B", "QE")]), set())

    def test_unmapped(self):
        with self.assertRaises(ValueError):
            conflict_pairs([], [("A", "OS")])

    def test_ambiguous(self):
        with self.assertRaises(ValueError):
            conflict_pairs([("A", "P1"), ("A", "P2")], [])

    def test_duplicate_exam(self):
        self.assertEqual(
            conflict_pairs([("A", "P1"), ("B", "P1")],
                           [("A", "OS"), ("B", "OS")]), set())
