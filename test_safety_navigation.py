import unittest
from unittest import mock

import safety


class SafetyNavigationTests(unittest.TestCase):
    def test_static_check_rejects_download_before_network_lookup(self):
        with mock.patch.object(safety, "_load_urlhaus") as load:
            ok, reason = safety.is_safe("https://example.com/payload.exe")
        self.assertFalse(ok)
        self.assertIn("위험 파일", reason)
        load.assert_not_called()

    def test_static_check_allows_normal_https_page_for_full_scan(self):
        ok, reason = safety.static_check("https://example.com/article")
        self.assertTrue(ok)
        self.assertIn("통과", reason)

    def test_shortener_is_not_followed_blindly(self):
        ok, reason = safety.static_check("https://bit.ly/unknown")
        self.assertFalse(ok)
        self.assertIn("목적지 불명", reason)


if __name__ == "__main__":
    unittest.main()
