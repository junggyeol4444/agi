import unittest
from unittest import mock

import browser_search


class _Paragraph:
    def inner_text(self):
        return "This is a sufficiently long factual paragraph used to verify reading."


class _Response:
    status = 200


class _Page:
    def __init__(self):
        self.url = "about:blank"
        self.visited = []

    def on(self, *_args):
        pass

    def goto(self, url, **_kwargs):
        self.url = url
        self.visited.append(url)
        return _Response()

    def query_selector_all(self, selector):
        return [_Paragraph()] if selector == "p" else []

    def evaluate(self, _script):
        return True

    def title(self):
        return "Safe article"

    def wait_for_timeout(self, _milliseconds):
        pass

    def close(self):
        pass


class _Context:
    def __init__(self):
        self.page = _Page()
        self.created = 0

    def new_page(self):
        self.created += 1
        return self.page


class BrowserNavigationTests(unittest.TestCase):
    def test_safe_result_is_opened_immediately_after_scan(self):
        context = _Context()
        with mock.patch.object(browser_search.safety, "is_safe",
                               return_value=(True, "검사 통과")), \
             mock.patch.object(browser_search, "HUMAN_LIKE", False), \
             mock.patch.object(browser_search, "SEE_LIKE_HUMAN", False), \
             mock.patch.object(browser_search, "_snap"):
            result = browser_search._read_page_in(
                "https://example.com/article", context)
        self.assertEqual(context.page.visited, ["https://example.com/article"])
        self.assertIn("factual paragraph", result["text"])
        self.assertEqual(result["safety"]["status"], "passed")

    def test_blocked_result_never_creates_page_or_navigates(self):
        context = _Context()
        with mock.patch.object(browser_search.safety, "is_safe",
                               return_value=(False, "악성 목록")):
            result = browser_search._read_page_in(
                "https://malware.example/payload", context)
        self.assertEqual(context.created, 0)
        self.assertEqual(context.page.visited, [])
        self.assertIn("blocked", result)


if __name__ == "__main__":
    unittest.main()
