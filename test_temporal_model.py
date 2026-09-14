import unittest

from experience import ExperienceMemoryMixin
from temporal_model import TemporalModelMixin


class TemporalHost(ExperienceMemoryMixin, TemporalModelMixin):
    def __init__(self):
        self.events = []
        self.event_seq = 0
        self.temporal_events = {}
        self.active_intervals = {}
        self.activity_durations = {}
        self.lived = 0


class TemporalModelTests(unittest.TestCase):
    def test_event_recording_preserves_before_after_relation(self):
        host = TemporalHost()
        host.lived = 2
        first = host.record_event("start", action="open")
        host.lived = 5
        second = host.record_event("finish", action="open")

        relation = host.temporal_relation(first["id"], second["id"])

        self.assertEqual(relation["relation"], "before")
        self.assertEqual(relation["elapsed"], 3)

    def test_unknown_event_does_not_get_invented_time(self):
        host = TemporalHost()

        self.assertFalse(host.temporal_relation(1, 2)["known"])

    def test_duration_requires_repeated_real_intervals(self):
        host = TemporalHost()
        for start, end in ((0, 4), (10, 16), (20, 25)):
            host.start_activity("charge", at=start)
            host.finish_activity("charge", at=end)

        duration = host.activity_duration("charge")

        self.assertTrue(duration["learned"])
        self.assertEqual(duration["mean"], 5.0)
        self.assertEqual(duration["range"], [4, 6])

    def test_finish_without_start_is_rejected(self):
        host = TemporalHost()

        result = host.finish_activity("unknown", at=3)

        self.assertFalse(result["finished"])


if __name__ == "__main__":
    unittest.main()
