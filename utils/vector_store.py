"""
ChromaDB 벡터 스토어 관리
"""
from langchain.vectorstores import Chroma
from langchain.embeddings import HuggingFaceEmbeddings
from typing import List
from langchain.schema import Document
import logging

logger = logging.getLogger(__name__)

class VectorStore:
    def __init__(self, 
                 persist_directory: str = "vectordb",
                 collection_name: str = "plc_manuals"):
        
        self.persist_directory = persist_directory
        self.collection_name = collection_name
        
        logger.info("🔧 Loading embedding model...")
        self.embeddings = HuggingFaceEmbeddings(
            model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2",
            model_kwargs={'device': 'cpu'},
            encode_kwargs={'normalize_embeddings': True}
        )
        
        self.vectorstore = None
        
    def create_vectorstore(self, documents: List[Document]):
        """벡터 스토어 생성"""
        logger.info(f"🗄️  Creating vector store with {len(documents)} documents")
        
        self.vectorstore = Chroma.from_documents(
            documents=documents,
            embedding=self.embeddings,
            persist_directory=self.persist_directory,
            collection_name=self.collection_name
        )
        
        self.vectorstore.persist()
        logger.info("✅ Vector store created and persisted")
        
    def load_vectorstore(self):
        """기존 벡터 스토어 로드"""
        logger.info("📥 Loading existing vector store")
        
        self.vectorstore = Chroma(
            persist_directory=self.persist_directory,
            embedding_function=self.embeddings,
            collection_name=self.collection_name
        )
        
        return self.vectorstore
    
    def search(self, query: str, k: int = 3):
        """유사도 검색"""
        if not self.vectorstore:
            self.load_vectorstore()
            
        results = self.vectorstore.similarity_search(query, k=k)
        return results
