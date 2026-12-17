from playwright.sync_api import sync_playwright
import logging
from typing import Optional, Dict
import time

class DynamicCrawler:
    def __init__(self, config: Optional[Dict] = None):
        self.config = {
            "wait_time": 5,
            "scroll_behavior": True,
            "javascript_enabled": True,
            "viewport_size": {"width": 1920, "height": 1080},
            "user_agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
        }
        if config:
            self.config.update(config)
        self.setup_logging()
        self._setup_playwright()

    def setup_logging(self):
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)

    def _setup_playwright(self):
        self.playwright = sync_playwright().start()
        self.browser = self.playwright.chromium.launch(
            headless=True,
            args=['--no-sandbox']
        )
        self.context = self.browser.new_context(
            viewport=self.config["viewport_size"],
            user_agent=self.config["user_agent"]
        )

    def get_page_content(self, url: str) -> str:
        try:
            page = self.context.new_page()
            page.goto(url, wait_until='networkidle')
            page.wait_for_timeout(self.config["wait_time"] * 1000)
            
            if self.config["scroll_behavior"]:
                self._scroll_page(page)
            
            content = page.content()
            page.close()
            return content
        except Exception as e:
            self.logger.error(f"Error fetching dynamic content from {url}: {e}")
            return ""

    def _scroll_page(self, page):
        try:
            prev_height = 0
            while True:
                curr_height = page.evaluate('document.documentElement.scrollHeight')
                if curr_height == prev_height:
                    break
                page.evaluate('window.scrollTo(0, document.documentElement.scrollHeight)')
                time.sleep(1)
                prev_height = curr_height
        except Exception as e:
            self.logger.warning(f"Error while scrolling: {e}")

    def close(self):
        try:
            self.context.close()
            self.browser.close()
            self.playwright.stop()
        except Exception as e:
            self.logger.error(f"Error closing browser: {e}")

    def __enter__(self):
        return self

    def __exit__(self, exc_type, exc_val, exc_tb):
        self.close()

if __name__ == "__main__":
    # Example usage
    with DynamicCrawler() as crawler:
        content = crawler.get_page_content("https://example.com")
        print(f"Content length: {len(content)}")
