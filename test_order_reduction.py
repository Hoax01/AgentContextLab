import unittest
from pathlib import Path

from examples.calibration_study.reduce_order import closer_neighbors, render, rule_lines


class OrderReductionTests(unittest.TestCase):
    def test_curated_pair_changes_only_two_rule_positions(self):
        root = Path(__file__).resolve().parent / "evidence"
        baseline = (root / "display-order-baseline.md").read_text(encoding="utf-8").splitlines()
        candidate = (root / "display-order-candidate.md").read_text(encoding="utf-8").splitlines()
        self.assertEqual(sorted(baseline), sorted(candidate))
        changed = [(a, b) for a, b in zip(baseline, candidate) if a != b]
        self.assertEqual(len(changed), 2)
        self.assertTrue(all(a.startswith("- ") and b.startswith("- ") for a, b in changed))

    def test_neighbors_preserve_rules_and_reduce_distance(self):
        template = "# Rules\n\n- a\n- b\n- c\n"
        rules = rule_lines(template)[2]
        reversed_rules = rules[::-1]
        neighbors = list(closer_neighbors(reversed_rules, rules))
        self.assertEqual(len(neighbors), 2)
        for neighbor in neighbors:
            self.assertEqual(sorted(neighbor), sorted(rules))
            self.assertNotEqual(render(template, neighbor), template)
        with self.assertRaises(ValueError):
            render(template, ["- a\n", "- b\n"])
