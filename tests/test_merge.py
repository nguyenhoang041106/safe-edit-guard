"""Two people changed the same text: both changes are kept, or it says where they clash."""
import random
import unittest

from guard.merge import Clash, merge


class Merge(unittest.TestCase):
    def test_changes_in_different_places(self):
        self.assertEqual(merge("a\nb\nc\nd\n", "A\nb\nc\nd\n", "a\nb\nc\nD\n"), "A\nb\nc\nD\n")

    def test_only_one_side_changed(self):
        self.assertEqual(merge("a\n", "a\n", "b\n"), "b\n")
        self.assertEqual(merge("a\n", "b\n", "a\n"), "b\n")

    def test_lines_added_right_after_a_removed_line_stay(self):
        self.assertEqual(merge("a\nset\n", "a\nset\nmine\n", "a\n"), "a\nmine\n")

    def test_lines_added_right_before_a_changed_line_stay(self):
        self.assertEqual(merge("a\nold\n", "a\nmine\nold\n", "a\nnew\n"), "a\nmine\nnew\n")

    def test_both_added_at_the_same_place_mine_comes_first(self):
        self.assertEqual(merge("a\n", "a\nmine\n", "a\nplan\n"), "a\nmine\nplan\n")

    def test_the_same_change_on_both_sides_counts_once(self):
        self.assertEqual(merge("a\nb\nc\n", "a\nB\nc\nd\n", "a\nB\nc\n"), "a\nB\nc\nd\n")
        self.assertEqual(merge("a\n", "a\nx\n", "a\nx\n"), "a\nx\n")

    def test_the_same_line_changed_in_two_ways_is_a_clash(self):
        with self.assertRaises(Clash) as caught:
            merge("a\nb\nc\n", "a\nmine\nc\n", "a\nplan\nc\n")
        self.assertEqual(caught.exception.lines, ["mine"])

    def test_a_line_written_into_a_removed_passage_is_a_clash(self):
        with self.assertRaises(Clash):
            merge("a\n1\n2\nb\n", "a\n1\nmine\n2\nb\n", "a\nb\n")

    def test_a_changed_line_that_the_other_side_removes_is_a_clash(self):
        with self.assertRaises(Clash):
            merge("a\nb\n", "a\nb and mine\n", "a\n")

    def test_texts_without_a_last_line_end(self):
        self.assertEqual(merge("a", "a\nmine", "a"), "a\nmine")
        self.assertEqual(merge("", "mine\n", ""), "mine\n")

    def test_the_last_lines_go_while_a_line_comes_after_them(self):
        self.assertEqual(merge("a\n\nset\n", "a\n", "a\n\nset\nhand\n"), "a\nhand\n")

    def test_the_first_lines_go_while_a_line_comes_before_them(self):
        self.assertEqual(merge("x\nset\nx\na\n", "x\na\n", "hand\nx\nset\nx\na\n"), "hand\nx\na\n")

    def test_no_line_of_mine_is_ever_lost(self):
        """Every line that only my side has is in the result, whatever the other side does."""
        chance = random.Random(7)
        merged = 0
        for _ in range(3000):
            base = [chance.choice("abc") + str(chance.randrange(4)) for _ in range(chance.randrange(12))]
            sides = []
            for side in ("mine", "plan"):
                lines = list(base)
                for n in range(chance.randrange(4)):
                    at = chance.randrange(len(lines) + 1)
                    lines[at:at + chance.randrange(3)] = [f"{side}{n}"] * chance.randrange(2)
                sides.append("\n".join(lines) + "\n")
            try:
                result = merge("\n".join(base) + "\n", *sides).split("\n")
            except Clash:
                continue
            merged += 1
            for side in sides:
                self.assertLessEqual({x for x in side.split("\n") if x[:4] in ("mine", "plan")}, set(result))
        self.assertGreater(merged, 1000)


if __name__ == "__main__":
    unittest.main()
