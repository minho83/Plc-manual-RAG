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
    
    def search(self, query: str, k: int = 10):
        """
        유사도 검색 (기술문서/카탈로그 최적화)
        
        기술문서/카탈로그 특성:
        - 키워드 중심 검색이 중요
        - 다양한 관련 정보 제공 필요
        - 더 많은 검색 결과로 컨텍스트 확보
        
        최적 설정:
        - 검색 결과: 10개 (더 많은 관련 정보)
        - 유사도 임계값: 1.0 (엄격한 필터링)
        """
        if not self.vectorstore:
            self.load_vectorstore()
        
        # 더 많은 후보 검색 (필터링 전)
        search_k = min(k * 2, 25)  # 필터링을 위해 더 많이 검색
        results_with_score = self.vectorstore.similarity_search_with_score(query, k=search_k)
        
        # 점수 로깅
        if results_with_score:
            scores = [score for _, score in results_with_score]
            logger.info(f"🔍 Search scores: min={min(scores):.3f}, max={max(scores):.3f}, avg={sum(scores)/len(scores):.3f}")
        
        # 유사도 점수로 정렬 (낮을수록 유사)
        sorted_results = sorted(results_with_score, key=lambda x: x[1])
        
        # 상위 k개 결과 선택 (유사도 임계값 1.0 이하 - 엄격한 필터링)
        filtered_results = []
        for doc, score in sorted_results:
            if len(filtered_results) >= k:
                break
            if score < 1.0:  # 기술문서는 더 엄격한 필터링
                filtered_results.append(doc)
        
        # 필터링 결과가 부족하면 상위 k개 반환 (유사도 1.2까지 확장)
        if len(filtered_results) < k:
            for doc, score in sorted_results:
                if len(filtered_results) >= k:
                    break
                if score < 1.2 and doc not in filtered_results:
                    filtered_results.append(doc)
            logger.info(f"⚠️  Expanded search to {len(filtered_results)} results (similarity < 1.2)")
        
        logger.info(f"📋 Returning {len(filtered_results)} search results")
        return filtered_results
