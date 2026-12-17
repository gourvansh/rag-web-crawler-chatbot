import json
import os
from typing import Dict, List
import openai
import pinecone
from dotenv import load_dotenv
from crawler_pipeline import CrawlerPipeline
from document_pipeline import DocumentPipeline

load_dotenv()

# Initialize OpenAI and Pinecone
openai.api_key = os.getenv("OPENAI_API_KEY")
pinecone.init(
    api_key=os.getenv("PINECONE_API_KEY"),
    environment=os.getenv("PINECONE_ENVIRONMENT")
)

class Pipeline:
    def __init__(self, config: Dict = None):
        self.config = config or {}
        self.index_name = self.config.get("index_name", "content-index")
        self.ensure_pinecone_index()
        
    def ensure_pinecone_index(self):
        """Create Pinecone index if it doesn't exist"""
        if self.index_name not in pinecone.list_indexes():
            pinecone.create_index(
                name=self.index_name,
                dimension=1536,  # OpenAI's ada-002 embedding dimension
                metric="cosine"
            )
        self.index = pinecone.Index(self.index_name)

    def generate_embedding(self, text: str) -> List[float]:
        """Generate embedding using OpenAI's API"""
        response = openai.Embedding.create(
            input=text,
            model="text-embedding-ada-002"
        )
        return response['data'][0]['embedding']

    def process_chunks(self, chunks: List[str], metadata: Dict) -> List[Dict]:
        """Process text chunks and generate embeddings"""
        results = []
        for i, chunk in enumerate(chunks):
            try:
                embedding = self.generate_embedding(chunk)
                results.append({
                    'id': f"{metadata.get('url', 'doc')}_{i}",
                    'values': embedding,
                    'metadata': {
                        **metadata,
                        'chunk_index': i,
                        'text': chunk
                    }
                })
            except Exception as e:
                print(f"Error processing chunk {i}: {e}")
        return results

    def upsert_to_pinecone(self, vectors: List[Dict]):
        """Upload vectors to Pinecone"""
        try:
            self.index.upsert(vectors=vectors)
        except Exception as e:
            print(f"Error upserting to Pinecone: {e}")

def lambda_handler(event, context):
    try:
        # Parse input
        body = json.loads(event.get('body', '{}'))
        url = body.get('url')
        config = body.get('config', {})
        
        if not url:
            return {
                'statusCode': 400,
                'body': json.dumps({'error': 'URL is required'})
            }

        # Initialize pipelines
        crawler = CrawlerPipeline(url, config.get('crawler_config'))
        doc_pipeline = DocumentPipeline(config.get('document_config'))
        main_pipeline = Pipeline(config.get('pipeline_config'))

        # Crawl website
        crawl_results = crawler.start()

        # Process documents
        documents = []
        for result in crawl_results:
            # Process webpage content
            if 'content' in result:
                chunks = doc_pipeline.chunk_text(result['content'])
                vectors = main_pipeline.process_chunks(
                    chunks,
                    {
                        'url': result['url'],
                        'title': result.get('title', ''),
                        'type': 'webpage'
                    }
                )
                main_pipeline.upsert_to_pinecone(vectors)

            # Process any documents found
            doc_results = doc_pipeline.process_documents([{
                'url': link
            } for link in result.get('links', [])
                if any(link.endswith(ext) for ext in doc_pipeline.config['supported_formats'])
            ])

            for doc in doc_results:
                if 'chunks' in doc:
                    vectors = main_pipeline.process_chunks(
                        doc['chunks'],
                        {
                            **doc.get('metadata', {}),
                            'type': 'document'
                        }
                    )
                    main_pipeline.upsert_to_pinecone(vectors)

        return {
            'statusCode': 200,
            'body': json.dumps({
                'message': 'Processing completed successfully',
                'pages_processed': len(crawl_results),
                'documents_processed': len(documents)
            })
        }

    except Exception as e:
        return {
            'statusCode': 500,
            'body': json.dumps({
                'error': str(e)
            })
        }

if __name__ == "__main__":
    # Local testing
    test_event = {
        'body': json.dumps({
            'url': 'https://example.com',
            'config': {
                'crawler_config': {
                    'max_depth': 2,
                    'dynamic_crawling': True
                }
            }
        })
    }
    result = lambda_handler(test_event, None)
    print(json.dumps(result, indent=2))
