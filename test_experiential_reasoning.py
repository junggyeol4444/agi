import unittest

from experience import ExperienceMemoryMixin
from experiential_reasoning import ExperientialReasoningMixin


class Host(ExperienceMemoryMixin, ExperientialReasoningMixin):
    def __init__(self):
        self.events = []
        self.event_seq = 0
        self.reasoning_traces = []
        self.reasoning_seq = 0
        self.lived = 0


class ExperientialReasoningTests(unittest.TestCase):
    def test_one_case_remains_a_hypothesis(self):
        host = Host()
        host.record_event("interaction", action="push", obj="door", outcome="open")
        result = host.reason_from_experience({"action": "push", "object": "door"})
        self.assertEqual(result["status"], "hypothesis")
        self.assertIsNone(result["conclusion"])

    def test_repeated_direct_cases_support_a_conclusion(self):
        host = Host()
        for room in ("a", "b"):
            host.record_event("interaction", action="push", obj="door",
                              outcome="open", context={"room": room})
        result = host.reason_from_experience({"action": "push", "object": "door"})
        self.assertEqual(result["status"], "supported")
        self.assertEqual(result["conclusion"], "open")

    def test_testimony_does_not_replace_lived_cases(self):
        host = Host()
        for _ in range(3):
            host.record_event("claim", action="push", obj="door",
                              outcome="open", source="testimony")
        result = host.reason_from_experience({"action": "push", "object": "door"})
        self.assertEqual(result["status"], "hypothesis")

    def test_conflicting_repeated_outcomes_are_preserved(self):
        host = Host()
        for outcome in ("open", "open", "stuck", "stuck"):
            host.record_event("interaction", action="push", obj="door", outcome=outcome)
        result = host.reason_from_experience({"action": "push", "object": "door"})
        self.assertEqual(result["status"], "conflict")
        self.assertIsNone(result["conclusion"])

    def test_reasoning_does_not_mutate_episodes(self):
        host = Host()
        host.record_event("interaction", action="look", outcome="seen")
        before = list(host.events)
        result = host.reason_from_experience({"action": "look"})
        self.assertEqual(host.events, before)
        self.assertEqual(host.reasoning_traces[0]["id"], result["id"])


if __name__ == "__main__":
    unittest.main()
