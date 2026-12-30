import unittest

from examples.direct_study.run import clean
from examples.click_study.build import variants as click_variants
from examples.itsdangerous_study.build import variants as encoding_variants
from examples.policy_study.make_variants import variants as receipt_variants
from examples.policy_study.reduce_policy import features, render


class DirectStudyTests(unittest.TestCase):
    def test_clean_python_and_fences(self):
        self.assertEqual(clean("  return x  "), "return x")
        self.assertEqual(clean("```python\nreturn x\n```"), "return x")
        with self.assertRaises(ValueError):
            clean("```python\nreturn x")

    def test_real_repo_variant_controls(self):
        for generate in (click_variants, encoding_variants):
            variants = generate()
            self.assertEqual(variants["baseline"], variants["aa"])
            self.assertEqual(set(variants), {"baseline", "aa", "reordered", "concise",
                                             "minimal", "narrative", "expanded"})
            self.assertLess(len(variants["minimal"]), len(variants["baseline"]))

    def test_reduction_endpoints_match_original_variants(self):
        for kind in ("concise", "expanded"):
            self.assertEqual(render(kind, []), receipt_variants()["baseline"])
            self.assertEqual(render(kind, features(kind)), receipt_variants()[kind])


if __name__ == "__main__":
    unittest.main()
