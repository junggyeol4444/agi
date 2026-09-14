import unittest

from abductive_reasoning import AbductiveReasoningMixin


class Host(AbductiveReasoningMixin):
    def __init__(self):
        self.abductive_inquiries = []
        self.abductive_seq = 0
        self.lived = 4


class AbductiveReasoningTests(unittest.TestCase):
    def test_first_plausible_explanation_is_not_automatically_selected(self):
        result = Host().compare_explanations(
            {"floor": "wet"}, [
                {"name": "rain", "predictions": {"floor": "wet"}},
                {"name": "spill", "predictions": {"floor": "wet"}},
            ])
        self.assertEqual(result["status"], "undecided")
        self.assertIsNone(result["selected"])

    def test_contradicted_explanation_is_removed(self):
        result = Host().compare_explanations(
            {"floor": "wet", "sky": "clear"}, [
                {"name": "rain", "predictions": {"floor": "wet", "sky": "cloudy"}},
                {"name": "spill", "predictions": {"floor": "wet"}},
            ])
        self.assertEqual(result["selected"], "spill")

    def test_missing_feature_is_not_counted_as_contradiction(self):
        result = Host().compare_explanations(
            {}, [{"name": "rain", "predictions": {"sky": "cloudy"}}])
        comparison = result["comparisons"][0]
        self.assertEqual(comparison["contradicted"], [])
        self.assertEqual(comparison["untested"], ["sky"])

    def test_next_test_separates_rival_explanations(self):
        result = Host().compare_explanations(
            {"floor": "wet"}, [
                {"name": "rain", "predictions": {"floor": "wet", "sky": "cloudy"}},
                {"name": "spill", "predictions": {"floor": "wet", "sky": "clear"}},
            ])
        self.assertEqual(result["next_test"]["feature"], "sky")
        self.assertEqual(result["next_test"]["predictions"]["rain"], "cloudy")

    def test_inquiry_is_audited(self):
        host = Host()
        result = host.compare_explanations({}, [])
        self.assertEqual(result["id"], 1)
        self.assertEqual(result["at"], 4)
        self.assertEqual(len(host.abductive_inquiries), 1)


if __name__ == "__main__":
    unittest.main()
