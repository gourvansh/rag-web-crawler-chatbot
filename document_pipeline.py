import os
from typing import Dict, List, Optional
import logging
from concurrent.futures import ThreadPoolExecutor
import PyPDF2
from docx import Document
from pptx import Presentation
import requests
from tqdm import tqdm
import magic
import hashlib

class DocumentPipeline:
    def __init__(self, config: Optional[Dict] = None):
        self.config = {
            "chunk_size": 1000,
            "overlap": 200,
            "concurrent_processing": 3,
            "supported_formats": ['.pdf', '.docx', '.pptx']
        }
        if config:
            self.config.update(config)
        self.setup_logging()

    def setup_logging(self):
        logging.basicConfig(
            level=logging.INFO,
            format='%(asctime)s - %(levelname)s - %(message)s'
        )
        self.logger = logging.getLogger(__name__)

    def download_document(self, url: str, output_path: str) -> Optional[str]:
        try:
            response = requests.get(url, stream=True)
            response.raise_for_status()
            
            # Detect file type using python-magic
            file_type = magic.from_buffer(response.content[:2048], mime=True)
            
            # Determine file extension
            if file_type == 'application/pdf':
                ext = '.pdf'
            elif file_type == 'application/vnd.openxmlformats-officedocument.wordprocessingml.document':
                ext = '.docx'
            elif file_type == 'application/vnd.openxmlformats-officedocument.presentationml.presentation':
                ext = '.pptx'
            else:
                self.logger.warning(f"Unsupported file type: {file_type}")
                return None

            file_path = os.path.join(output_path, hashlib.md5(url.encode()).hexdigest() + ext)
            
            with open(file_path, 'wb') as f:
                for chunk in response.iter_content(chunk_size=8192):
                    if chunk:
                        f.write(chunk)
            
            return file_path

        except Exception as e:
            self.logger.error(f"Error downloading document from {url}: {e}")
            return None

    def process_pdf(self, file_path: str) -> Dict:
        try:
            with open(file_path, 'rb') as file:
                pdf_reader = PyPDF2.PdfReader(file)
                text_content = []
                metadata = pdf_reader.metadata or {}
                
                for page in pdf_reader.pages:
                    text_content.append(page.extract_text())

                return {
                    'content': '\n'.join(text_content),
                    'metadata': metadata,
                    'pages': len(pdf_reader.pages)
                }
        except Exception as e:
            self.logger.error(f"Error processing PDF {file_path}: {e}")
            return {}

    def process_docx(self, file_path: str) -> Dict:
        try:
            doc = Document(file_path)
            content = []
            
            for paragraph in doc.paragraphs:
                if paragraph.text.strip():
                    content.append(paragraph.text)

            metadata = {
                'core_properties': {
                    'author': doc.core_properties.author,
                    'created': doc.core_properties.created,
                    'modified': doc.core_properties.modified,
                }
            }

            return {
                'content': '\n'.join(content),
                'metadata': metadata,
                'paragraphs': len(doc.paragraphs)
            }
        except Exception as e:
            self.logger.error(f"Error processing DOCX {file_path}: {e}")
            return {}

    def process_pptx(self, file_path: str) -> Dict:
        try:
            prs = Presentation(file_path)
            content = []
            
            for slide in prs.slides:
                slide_content = []
                for shape in slide.shapes:
                    if hasattr(shape, "text"):
                        slide_content.append(shape.text)
                content.append('\n'.join(slide_content))

            return {
                'content': '\n'.join(content),
                'metadata': {},
                'slides': len(prs.slides)
            }
        except Exception as e:
            self.logger.error(f"Error processing PPTX {file_path}: {e}")
            return {}

    def chunk_text(self, text: str) -> List[str]:
        chunks = []
        words = text.split()
        current_chunk = []
        current_size = 0

        for word in words:
            word_size = len(word)
            if current_size + word_size > self.config["chunk_size"]:
                chunks.append(' '.join(current_chunk))
                overlap_start = max(0, len(current_chunk) - self.config["overlap"])
                current_chunk = current_chunk[overlap_start:]
                current_size = sum(len(w) for w in current_chunk) + len(current_chunk) - 1

            current_chunk.append(word)
            current_size += word_size + 1

        if current_chunk:
            chunks.append(' '.join(current_chunk))

        return chunks

    def process_document(self, file_path: str) -> Dict:
        ext = os.path.splitext(file_path)[1].lower()
        
        if ext not in self.config["supported_formats"]:
            self.logger.warning(f"Unsupported file format: {ext}")
            return {}

        processors = {
            '.pdf': self.process_pdf,
            '.docx': self.process_docx,
            '.pptx': self.process_pptx
        }

        result = processors[ext](file_path)
        if result and 'content' in result:
            result['chunks'] = self.chunk_text(result['content'])
        
        return result

    def process_documents(self, documents: List[Dict]) -> List[Dict]:
        results = []
        with ThreadPoolExecutor(max_workers=self.config["concurrent_processing"]) as executor:
            futures = []
            for doc in documents:
                if 'url' in doc:
                    file_path = self.download_document(doc['url'], 'downloads')
                    if file_path:
                        futures.append(
                            executor.submit(self.process_document, file_path)
                        )

            for future in tqdm(futures, desc="Processing documents"):
                result = future.result()
                if result:
                    results.append(result)

        return results
