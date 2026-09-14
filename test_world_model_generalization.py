import unittest

from planner import PlannerMixin
from world_model import WorldModelMixin


class Host(WorldModelMixin, PlannerMixin):
    def __init__(self):
        self.transition_model = {}
        self.action_schemas = {}
        self.plans = []
        self.lived = 0


class WorldModelGeneralizationTests(unittest.TestCase):
    def test_single_state_repetition_does_not_claim_generality(self):
        host = Host()
        for _ in range(4):
            host.learn_transition({"door": "closed", "room": "a"}, "push",
                                  {"door": "open", "room": "a"})
        prediction = host.predict_effects({"door": "closed", "room": "b"}, "push")
        self.assertFalse(prediction["known"])

    def test_common_effect_transfers_to_unseen_state(self):
        host = Host()
        for room in ("a", "b", "c"):
            host.learn_transition({"door": "closed", "room": room}, "push",
                                  {"door": "open", "room": room})
        prediction = host.predict_effects({"door": "closed", "room": "new"}, "push")
        self.assertTrue(prediction["known"])
        self.assertTrue(prediction["generalized"])
        self.assertEqual(prediction["outcomes"][0]["state"],
                         {"door": "open", "room": "new"})

    def test_conflicting_effect_is_not_transferred(self):
        host = Host()
        outcomes = ("open", "locked", "open", "locked")
        for room, door in zip(("a", "b", "c", "d"), outcomes):
            host.learn_transition({"door": "closed", "room": room}, "push",
                                  {"door": door, "room": room})
        self.assertFalse(host.action_schema("push")["known"])

    def test_planner_can_use_cross_context_action_schema(self):
        host = Host()
        for room in ("a", "b", "c"):
            host.learn_transition({"door": "closed", "room": room}, "push",
                                  {"door": "open", "room": room})
        plan = host.plan_actions({"door": "closed", "room": "z"},
                                 {"door": "open"}, ["push"])
        self.assertEqual(plan["status"], "planned")
        self.assertEqual(plan["actions"], ["push"])


if __name__ == "__main__":
    unittest.main()
