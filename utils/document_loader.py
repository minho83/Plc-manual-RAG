"""
PDF 매뉴얼 로더
"""
import os
from typing import List
from pathlib import Path
from langchain.document_loaders import PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.schema import Document
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ManualLoader:
    def __init__(self, manual_dir: str = "data/manuals"):
        self.manual_dir = Path(manual_dir)
        self.manual_dir.mkdir(parents=True, exist_ok=True)
        
    def load_pdfs(self) -> List[Document]:
        """PDF 매뉴얼 로드"""
        logger.info(f"📂 Loading PDFs from {self.manual_dir}")
        
        pdf_files = list(self.manual_dir.glob("**/*.pdf"))
        logger.info(f"📄 Found {len(pdf_files)} PDF files")
        
        documents = []
        for pdf_file in pdf_files:
            try:
                loader = PyPDFLoader(str(pdf_file))
                docs = loader.load()
                
                for doc in docs:
                    doc.metadata['source_file'] = pdf_file.name
                    doc.metadata['file_type'] = 'pdf'
                    
                documents.extend(docs)
                logger.info(f"✅ Loaded: {pdf_file.name} ({len(docs)} pages)")
                
            except Exception as e:
                logger.error(f"❌ Error loading {pdf_file.name}: {e}")
                
        return documents
    
    def split_documents(self, documents: List[Document], 
                       chunk_size: int = 1000, 
                       chunk_overlap: int = 200) -> List[Document]:
        """문서를 청크로 분할"""
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=len,
        )
        
        chunks = text_splitter.split_documents(documents)
        logger.info(f"✂️  Split into {len(chunks)} chunks")
        
        return chunks
