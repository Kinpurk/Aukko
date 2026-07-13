from __future__ import annotations

from dataclasses import dataclass
import random
import re
import time

from bs4 import BeautifulSoup
import requests
from requests.adapters import HTTPAdapter
from urllib3.util.retry import Retry

from .text_processing import TextCorpus, build_corpus, looks_like_url


try:
    from selenium import webdriver
    from selenium.webdriver.chrome.options import Options
    from selenium.webdriver.common.by import By
    from selenium.webdriver.support import expected_conditions as EC
    from selenium.webdriver.support.ui import WebDriverWait

    SELENIUM_AVAILABLE = True
except ImportError:
    SELENIUM_AVAILABLE = False


@dataclass(frozen=True)
class ScrapeResult:
    corpus: TextCorpus
    source: str


class ScrapeError(Exception):
    pass


def is_selenium_available() -> bool:
    return SELENIUM_AVAILABLE


def normalize_url(url: str) -> str:
    stripped_url = url.strip()
    if stripped_url.startswith(("http://", "https://")):
        return stripped_url

    return f"https://{stripped_url}"


def scrape_webpage(url: str) -> ScrapeResult:
    session = _create_session()
    headers = {**_random_user_agent_header(), **_browser_headers()}

    try:
        time.sleep(random.uniform(0.3, 0.8))
        response = session.get(normalize_url(url), headers=headers, timeout=15)
    except requests.exceptions.Timeout as error:
        raise ScrapeError("The page took too long to respond. Try another URL.") from error
    except requests.exceptions.RequestException as error:
        raise ScrapeError("Could not load the page. Check the URL and try again.") from error

    if response.status_code != 200:
        raise ScrapeError(_http_error_message(response.status_code))

    content_type = response.headers.get("Content-Type", "").lower()
    if "text/html" not in content_type and "application/xhtml+xml" not in content_type:
        raise ScrapeError("The URL does not point to a readable HTML page.")

    text = _extract_text(response.content)
    return _build_result(text, "standard scraper")


def scrape_with_selenium(url: str) -> ScrapeResult:
    if not SELENIUM_AVAILABLE:
        raise ScrapeError("Browser automation is not installed.")

    chrome_options = Options()
    chrome_options.add_argument("--headless")
    chrome_options.add_argument("--no-sandbox")
    chrome_options.add_argument("--disable-dev-shm-usage")
    chrome_options.add_argument("--disable-blink-features=AutomationControlled")
    chrome_options.add_argument("--disable-gpu")
    chrome_options.add_argument("--window-size=1920,1080")
    chrome_options.add_argument(
        "user-agent=Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
    )
    chrome_options.add_experimental_option("excludeSwitches", ["enable-automation"])
    chrome_options.add_experimental_option("useAutomationExtension", False)

    try:
        driver = webdriver.Chrome(options=chrome_options)
    except Exception as error:
        raise ScrapeError("Could not start browser automation. Check ChromeDriver installation.") from error

    try:
        driver.execute_script("Object.defineProperty(navigator, 'webdriver', {get: () => undefined})")
        driver.get(normalize_url(url))
        time.sleep(3)

        try:
            WebDriverWait(driver, 10).until(EC.presence_of_element_located((By.TAG_NAME, "body")))
        except Exception:
            pass

        driver.execute_script("window.scrollTo(0, document.body.scrollHeight / 3);")
        time.sleep(1)
        driver.execute_script("window.scrollTo(0, document.body.scrollHeight / 1.5);")
        time.sleep(1)
        html = driver.page_source
    finally:
        driver.quit()

    text = _extract_text(html)
    return _build_result(text, "browser scraper")


def _create_session() -> requests.Session:
    session = requests.Session()
    retry_strategy = Retry(
        total=3,
        backoff_factor=1,
        status_forcelist=[429, 500, 502, 503, 504],
        allowed_methods=["HEAD", "GET", "OPTIONS"],
    )
    adapter = HTTPAdapter(max_retries=retry_strategy)
    session.mount("http://", adapter)
    session.mount("https://", adapter)
    return session


def _browser_headers() -> dict[str, str]:
    return {
        "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) "
        "AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        "Accept": "text/html,application/xhtml+xml,application/xml;q=0.9,image/webp,*/*;q=0.8",
        "Accept-Language": "en-US,en;q=0.5",
        "Accept-Encoding": "gzip, deflate",
        "DNT": "1",
        "Connection": "keep-alive",
        "Upgrade-Insecure-Requests": "1",
        "Referer": "https://www.google.com/",
    }


def _random_user_agent_header() -> dict[str, str]:
    user_agents = (
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10_15_7) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        "Mozilla/5.0 (X11; Linux x86_64) AppleWebKit/537.36 "
        "(KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36",
        "Mozilla/5.0 (Windows NT 10.0; Win64; x64; rv:89.0) Gecko/20100101 Firefox/89.0",
        "Mozilla/5.0 (Macintosh; Intel Mac OS X 10.15; rv:89.0) Gecko/20100101 Firefox/89.0",
    )
    return {"User-Agent": random.choice(user_agents)}


def _http_error_message(status_code: int) -> str:
    if status_code in {401, 403}:
        return (
            "This website blocked automatic reading. "
            "Try a different article, another website, or a page that does not require login."
        )

    if status_code == 404:
        return "This page was not found. Check the URL or try another page."

    if status_code == 429:
        return "This website is receiving too many requests right now. Wait a bit or try another page."

    if 500 <= status_code <= 599:
        return "This website is having a server problem right now. Try again later or use another page."

    return "This page could not be opened by the app. Check the URL or try another page."


def _extract_text(html: bytes | str) -> str:
    soup = BeautifulSoup(html, "html.parser")

    for element in soup(["script", "style", "nav", "header", "footer", "aside"]):
        element.decompose()

    for anchor in soup.find_all("a"):
        if looks_like_url(anchor.get_text(strip=True)):
            anchor.decompose()

    return re.sub(r"\s+", " ", soup.get_text(separator=" ", strip=True)).strip()


def _build_result(text: str, source: str) -> ScrapeResult:
    corpus = build_corpus(text)
    if not corpus.sentences or not corpus.words:
        raise ScrapeError("Could not extract enough readable text from the page.")

    return ScrapeResult(corpus=corpus, source=source)
