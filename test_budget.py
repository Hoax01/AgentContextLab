import unittest
from unittest.mock import Mock, patch

from agentlab import budget


class BudgetTests(unittest.TestCase):
    def test_unbounded_call_avoids_preflight(self):
        model = Mock(return_value=("{}", {"total_tokens": 20}))
        with patch.object(budget, "prompt_tokens", side_effect=AssertionError):
            self.assertEqual(budget.call("url", [], 1, 0.2, 0, None, model)[0], "{}")
        model.assert_called_once_with("url", [], 1, 0.2)

    def test_budget_caps_completion(self):
        model = Mock(return_value=("{}", {"total_tokens": 99}))
        with patch.object(budget, "prompt_tokens", return_value=60):
            budget.call("url", [], 1, 0.2, 10, 100, model)
        model.assert_called_once_with("url", [], 1, 0.2, max_tokens=22)

    def test_exhausted_budget_does_not_call_model(self):
        model = Mock()
        with patch.object(budget, "prompt_tokens", return_value=95), self.assertRaises(budget.BudgetExhausted):
            budget.call("url", [], 1, 0.2, 0, 100, model)
        model.assert_not_called()

    def test_usage_required(self):
        with patch.object(budget, "prompt_tokens", return_value=10), self.assertRaises(ValueError):
            budget.call("url", [], 1, 0.2, 0, 100, Mock(return_value=("{}", {})))


if __name__ == "__main__":
    unittest.main()
