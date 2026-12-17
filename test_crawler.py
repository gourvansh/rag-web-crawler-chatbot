from crawler_pipeline import CrawlerPipeline
from chatbot import Chatbot
import logging
import os
from dotenv import load_dotenv
import json

logging.basicConfig(
    level=logging.INFO,
    format='%(asctime)s - %(levelname)s - %(message)s'
)

def crawl_website(url: str):
    """Crawl a website and return the results"""
    crawler = CrawlerPipeline(
        start_url=url,
        config={
            "max_depth": 2,
            "max_pages": 10,
            "dynamic_crawling": True,
            "fetch_sitemap": True
        }
    )
    
    print(f"Starting web crawl of {url}...")
    return crawler.start()

def save_results(results, filename="crawled_data.json"):
    """Save crawled results to a file"""
    with open(filename, 'w', encoding='utf-8') as f:
        json.dump(results, f, indent=2)
    print(f"\nCrawled data saved to {filename}")

def main():
    try:
        
        load_dotenv()
        
    
        chatbot = Chatbot()
        
        
        results = crawl_website("https://example.com/")
        print(f"\nCrawling completed! Pages crawled: {len(results)}")
        
        
        save_results(results)
        
        
        print("\nCrawled pages summary:")
        for result in results:
            print(f"URL: {result['url']}")
            print(f"Title: {result.get('title', 'No title')}")
            print(f"Content length: {len(result.get('content', ''))}")
            print("-" * 50)
        
        
        print("\nProcessing and storing documents...")
        chatbot.add_documents(results)
        print("Documents stored successfully!")
        
        
        print("\nChat with the bot (type 'exit' to quit, 'clear' to clear conversation):")
        while True:
            user_input = input("\nASK: ").strip()
            
            if user_input.lower() == 'exit':
                break
            elif user_input.lower() == 'clear':
                chatbot.clear_conversation()
                print("Conversation cleared!")
                continue
            
            response = chatbot.chat(user_input)
            print(f"\nBot: {response}")

    except Exception as e:
        print(f"Error: {str(e)}")

if __name__ == "__main__":
    main()
