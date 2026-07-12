import unittest
from unittest.mock import patch

from aukko.web_scraper import ScrapeError, normalize_url, scrape_webpage


class FakeResponse:
    def __init__(self, status_code: int, content_type: str = "text/html") -> None:
        self.status_code = status_code
        self.headers = {"Content-Type": content_type}
        self.content = b""


class FakeSession:
    def __init__(self, response: FakeResponse) -> None:
        self.response = response

    def get(self, url: str, headers: dict[str, str], timeout: int) -> FakeResponse:
        return self.response


class WebScraperTests(unittest.TestCase):
    def test_normalize_url_adds_https_when_missing(self) -> None:
        self.assertEqual(normalize_url("example.com/article"), "https://example.com/article")
        self.assertEqual(normalize_url("http://example.com"), "http://example.com")
        self.assertEqual(normalize_url("https://example.com"), "https://example.com")

    def test_403_error_explains_site_blocking(self) -> None:
        with self.assertRaisesRegex(ScrapeError, "blocked automatic reading"):
            self.scrape_with_status(403)

    def test_404_error_explains_missing_page(self) -> None:
        with self.assertRaisesRegex(ScrapeError, "not found"):
            self.scrape_with_status(404)

    def test_429_error_explains_rate_limit(self) -> None:
        with self.assertRaisesRegex(ScrapeError, "too many requests"):
            self.scrape_with_status(429)

    def test_500_error_explains_server_problem(self) -> None:
        with self.assertRaisesRegex(ScrapeError, "server problem"):
            self.scrape_with_status(500)

    def test_non_html_response_is_rejected_readably(self) -> None:
        response = FakeResponse(200, "application/pdf")
        with patch("aukko.web_scraper._create_session", return_value=FakeSession(response)):
            with patch("aukko.web_scraper.time.sleep", return_value=None):
                with self.assertRaisesRegex(ScrapeError, "readable HTML page"):
                    scrape_webpage("https://example.com/file.pdf")

    def scrape_with_status(self, status_code: int) -> None:
        response = FakeResponse(status_code)
        with patch("aukko.web_scraper._create_session", return_value=FakeSession(response)):
            with patch("aukko.web_scraper.time.sleep", return_value=None):
                scrape_webpage("https://example.com/article")


if __name__ == "__main__":
    unittest.main()
