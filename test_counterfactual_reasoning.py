import unittest

from counterfactual_reasoning import CounterfactualReasoningMixin
from world_model import WorldModelMixin


class CounterfactualHost(CounterfactualReasoningMixin, WorldModelMixin):
    def __init__(self):
        self.transition_model = {}
        self.counterfactual_queries = []
        self.counterfactual_seq = 0
        self.lived = 7


class CounterfactualReasoningTests(unittest.TestCase):
    def test_unexperienced_alternative_is_not_invented(self):
        host = CounterfactualHost()

        result = host.counterfactual(
            {"door": "closed"}, "wait", {"door": "closed"}, "push")

        self.assertFalse(result["known"])
        self.assertEqual(result["status"], "unknown")

    def test_repeated_alternative_experience_supports_comparison(self):
        host = CounterfactualHost()
        state = {"door": "closed"}
        for _ in range(3):
            host.learn_transition(state, "push", {"door": "open"})

        result = host.counterfactual(
            state, "wait", {"door": "closed"}, "push")

        self.assertEqual(result["status"], "supported_prediction")
        self.assertTrue(result["differs_from_actual"])
        self.assertEqual(result["most_likely"]["state"], {"door": "open"})
        self.assertEqual(result["actual"]["evidence"], "provided_assumption")
        self.assertEqual(result["alternative"]["evidence"], "model_prediction")

    def test_variable_alternative_is_reported_as_uncertain(self):
        host = CounterfactualHost()
        state = {"switch": "off"}
        host.learn_transition(state, "toggle", {"light": "on"})
        host.learn_transition(state, "toggle", {"light": "off"})

        result = host.counterfactual(
            state, "wait", {"light": "off"}, "toggle")

        self.assertTrue(result["known"])
        self.assertEqual(result["status"], "uncertain")
        self.assertEqual(len(result["possible_outcomes"]), 2)

    def test_queries_are_audited_without_changing_world_model(self):
        host = CounterfactualHost()
        before = dict(host.transition_model)

        result = host.counterfactual({}, "stay", {}, "look")

        self.assertEqual(host.transition_model, before)
        self.assertEqual(host.counterfactual_queries[0]["id"], result["id"])
        self.assertEqual(result["at"], 7)

    def test_missing_claimed_event_is_not_treated_as_observed(self):
        host = CounterfactualHost()
        host.events = []

        result = host.counterfactual(
            {}, "stay", {}, "look", actual_event_id=99)

        self.assertFalse(result["known"])
        self.assertIn("기록된", result["reason"])


if __name__ == "__main__":
    unittest.main()
