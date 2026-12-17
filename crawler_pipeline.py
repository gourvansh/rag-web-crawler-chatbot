from bs4 import BeautifulSoup
import requests
from urllib.parse import urljoin, urlparse
from typing import List, Dict, Set
import logging
from concurrent.futures import ThreadPoolExecutor
import time
from playwright.sync_api import sync_playwright

class CrawlerPipeline:
    def __init__(self, start_url: str, config: Dict = None):
        self.start_url = start_url
        self.domain = urlparse(start_url).netloc
        self.visited_urls: Set[str] = set()
        self.config = {
            "max_depth": 3,
            "max_pages": 1000,
            "concurrent_requests": 5,
            "dynamic_crawling": False,
            "respect_robots_txt": True,
            "fetch_sitemap": True,
            "headers": {
                "User-Agent": "Mozilla/5.0 (Windows NT 10.0; Win64; x64) AppleWebKit/537.36 (KHTML, like Gecko) Chrome/91.0.4472.124 Safari/537.36"
            },
            "timeout": 30,
            "retry_count": 3,
            "delay_between_requests": 1
        }
        if config:
            self.config.update(config)
        
        self.logger = logging.getLogger(__name__)
        self.results = []

    def _get_page_content(self, url: str) -> Dict:
        """Get content from a page using either static or dynamic crawling"""
        if self.config["dynamic_crawling"]:
            try:
                with sync_playwright() as p:
                    browser = p.chromium.launch(proxy=None)
                    context = browser.new_context(proxy=None)
                    page = context.new_page()
                    page.goto(url, timeout=self.config["timeout"] * 1000)
                    
                    page.wait_for_load_state("networkidle")
                    
                    page.evaluate("window.scrollTo(0, document.body.scrollHeight)")
                    time.sleep(2)  
                    content = page.content()
                    title = page.title()
                    browser.close()
                    return {"html": content, "title": title}
            except Exception as e:
                self.logger.error(f"Error fetching dynamic content from {url}: {str(e)}")
                
                return self._get_static_content(url)
        else:
            return self._get_static_content(url)

    def _get_static_content(self, url: str) -> Dict:
        """Get content from a page using static crawling"""
        for _ in range(self.config["retry_count"]):
            try:
                response = requests.get(
                    url,
                    headers=self.config["headers"],
                    timeout=self.config["timeout"],
                    proxies=None,
                    verify=False
                )
                response.raise_for_status()
                return {"html": response.text, "title": None}
            except Exception as e:
                self.logger.error(f"Error fetching {url}: {str(e)}")
                time.sleep(self.config["delay_between_requests"])
        return {"html": "", "title": None}

    def _extract_content(self, url: str, html: str, title: str = None) -> Dict:
        """Extract useful content from HTML"""
        try:
            soup = BeautifulSoup(html, 'html.parser')
            
            
            if not title:
                title = soup.title.string if soup.title else ""
            
            
            meta_desc = ""
            meta_tag = soup.find("meta", attrs={"name": "description"})
            if meta_tag:
                meta_desc = meta_tag.get("content", "")
            
            
            for tag in soup.find_all(['nav', 'header', 'footer', 'script', 'style']):
                tag.decompose()
            
            
            content = " ".join([text.strip() for text in soup.stripped_strings])
            
            
            links = []
            for link in soup.find_all('a', href=True):
                href = link['href']
                if href.startswith('/'):
                    href = urljoin(url, href)
                if href.startswith('http'):
                    links.append(href)
            
            return {
                "url": url,
                "title": title,
                "description": meta_desc,
                "content": content,
                "links": links
            }
            
        except Exception as e:
            self.logger.error(f"Error extracting content from {url}: {str(e)}")
            return {
                "url": url,
                "title": title or "",
                "description": "",
                "content": "",
                "links": []
            }

    def _crawl_page(self, url: str, depth: int = 0) -> List[Dict]:
        """Crawl a single page and its links up to max_depth"""
        if depth >= self.config["max_depth"] or len(self.results) >= self.config["max_pages"]:
            return []
        
        if url in self.visited_urls:
            return []
        
        self.visited_urls.add(url)
        
        
        if urlparse(url).netloc != self.domain:
            return []
        
        
        page_data = self._get_page_content(url)
        if not page_data["html"]:
            return []
        
        
        result = self._extract_content(url, page_data["html"], page_data["title"])
        self.results.append(result)
        
        
        with ThreadPoolExecutor(max_workers=self.config["concurrent_requests"]) as executor:
            futures = []
            for link in result["links"]:
                if link not in self.visited_urls and urlparse(link).netloc == self.domain:
                    futures.append(executor.submit(self._crawl_page, link, depth + 1))
            
            for future in futures:
                future.result()
        
        return self.results

    def start(self) -> List[Dict]:
        """Start crawling from the start URL"""
        self.logger.info(f"Starting crawl from {self.start_url}")
        try:
            self._crawl_page(self.start_url)
            self.logger.info(f"Crawl completed. Processed {len(self.results)} pages")
            return self.results
        except Exception as e:
            self.logger.error(f"Error during crawl: {str(e)}")
            return self.results

if __name__ == "__main__":
    
    crawler = CrawlerPipeline(
        start_url="https://example.com",
        config={
            "max_depth": 3,
            "dynamic_crawling": True
        }
    )
    results = crawler.start()
