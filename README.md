# RAG Web Crawler Chatbot

A Python pipeline that crawls a website, extracts text from web pages and linked documents (PDF, DOCX, PPTX), stores OpenAI embeddings in Pinecone, and answers questions about the crawled content with a GPT chatbot.

## How it works

```mermaid
flowchart LR
    A[Start URL] --> B[CrawlerPipeline<br/>requests + BeautifulSoup<br/>or Playwright for JS pages]
    B --> C[Page text, title,<br/>description, links]
    C --> D[DocumentPipeline<br/>PDF / DOCX / PPTX<br/>download and chunking]
    C --> E[OpenAI embeddings<br/>text-embedding-ada-002]
    D --> E
    E --> F[(Pinecone index<br/>chatbot-index)]
    G[User question] --> H[Embed question]
    H --> F
    F --> I[Top matching chunks]
    I --> J[GPT-3.5 Turbo<br/>with retrieved context]
    J --> K[Answer]
```

There are two ways to run the pipeline:

- **Local script** (`test_crawler.py`): crawls a site, saves the pages to `crawled_data.json`, upserts them into Pinecone, then starts a command-line chat loop.
- **AWS Lambda handler** (`lambda_function.py`): takes a JSON event with a `url` and optional `config`, crawls the site, chunks page text and linked documents, and upserts the embeddings into Pinecone. It returns the number of pages processed.

## Features

- Same-domain crawling with configurable `max_depth`, `max_pages`, retries, timeout and request delay.
- Static fetching with `requests`, or JavaScript rendering with headless Chromium through Playwright (falls back to static fetching on failure).
- Content extraction that drops `nav`, `header`, `footer`, `script` and `style` elements and collects the page title, meta description and links.
- Document ingestion: downloads linked PDF, DOCX and PPTX files, detects the type with `python-magic`, extracts text and splits it into overlapping word chunks.
- Retrieval-augmented answers: the question is embedded, the top 3 Pinecone matches are added to the system prompt, and the last 10 conversation messages are kept as history.
- Creates the Pinecone index (`chatbot-index`, 1536 dimensions, cosine) if it does not exist.

## Tech stack

Python, requests, BeautifulSoup, Playwright, PyPDF2, python-docx, python-pptx, python-magic, OpenAI API, Pinecone, AWS Lambda.

## Setup

Requires Python 3.10 or newer, an OpenAI API key and a Pinecone account.

```bash
python -m venv .venv
source .venv/bin/activate
pip install -r requirements.txt
playwright install chromium
cp .env.example .env   # then fill in your keys
```

Environment variables (read from `.env` in the project root):

| Variable | Purpose |
| --- | --- |
| `OPENAI_API_KEY` | Embeddings and chat completions |
| `PINECONE_API_KEY` | Pinecone access |
| `PINECONE_ENVIRONMENT` | Pinecone environment (for the Pinecone 2.x client used here) |

## Usage

Run the crawler and chat locally. Edit the start URL in `test_crawler.py` (it defaults to `https://example.com/`):

```bash
python test_crawler.py
```

In the chat, type `clear` to reset the conversation or `exit` to quit.

Crawl only:

```bash
python crawler_pipeline.py
```

Run the Lambda handler locally with its built-in test event:

```bash
python lambda_function.py
```

## Project structure

```text
chatbot.py             Chatbot class: embeddings, Pinecone lookup, GPT chat with history
crawler_pipeline.py    CrawlerPipeline: static and dynamic crawling, content extraction
document_pipeline.py   DocumentPipeline: PDF, DOCX and PPTX download, extraction and chunking
dynamic_crawling.py    DynamicCrawler: Playwright helper for JavaScript-rendered pages
lambda_function.py     AWS Lambda handler that crawls, chunks and upserts into Pinecone
test_crawler.py        Local end-to-end script: crawl, save JSON, index, chat loop
requirements.txt       Pinned Python dependencies
workflow_chart.md      Mermaid workflow chart of the pipeline
```

## Notes and limitations

- `respect_robots_txt`, `fetch_sitemap` and `concurrent_requests` appear in the crawler config, but robots.txt and sitemaps are not read and pages are fetched one at a time.
- Static requests are sent with TLS certificate verification disabled (`verify=False`).
- The code uses the Pinecone 2.x client API (`pinecone-client` 2.2.4); newer Pinecone SDKs use a different interface.
- Only crawl sites you are allowed to crawl.

## License

[MIT](LICENSE)
