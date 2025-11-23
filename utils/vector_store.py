"""
FAISS 벡터 스토어 관리 (대용량 데이터 최적화)
"""
from langchain_community.vectorstores import FAISS
from langchain_community.embeddings import HuggingFaceEmbeddings
from typing import List
from langchain.schema import Document
from pathlib import Path
import logging

logger = logging.getLogger(__name__)

class VectorStore:
    def __init__(self, 
                 persist_directory: str = "vectordb",
                 index_name: str = "faiss_index"):
        
        self.persist_directory = Path(persist_directory)
        self.persist_directory.mkdir(parents=True, exist_ok=True)
        self.index_name = index_name
        self.index_path = self.persist_directory / index_name
        
        logger.info("🔧 Loading embedding model...")
        self.embeddings = HuggingFaceEmbeddings(
            model_name="intfloat/multilingual-e5-base",  # 업그레이드된 임베딩 모델
            model_kwargs={'device': 'cpu'},
            encode_kwargs={'normalize_embeddings': True}
        )
        
        self.vectorstore = None
        
    def create_vectorstore(self, documents: List[Document]):
        """벡터 스토어 생성 및 저장"""
        logger.info(f"🗄️  Creating FAISS vector store with {len(documents)} documents")
        
        # FAISS 벡터 스토어 생성
        self.vectorstore = FAISS.from_documents(
            documents=documents,
            embedding=self.embeddings
        )
        
        # FAISS 인덱스 저장
        self.vectorstore.save_local(str(self.index_path))
        logger.info(f"✅ FAISS vector store created and saved to {self.index_path}")
        
    def load_vectorstore(self):
        """기존 FAISS 벡터 스토어 로드"""
        logger.info(f"📥 Loading existing FAISS vector store from {self.index_path}")
        
        # FAISS 인덱스 파일 확인
        index_file = self.index_path / "index.faiss"
        pkl_file = self.index_path / "index.pkl"
        
        if not index_file.exists() or not pkl_file.exists():
            logger.warning(f"⚠️  FAISS index not found at {self.index_path}")
            return None
        
        try:
            # 최신 langchain_community에서는 allow_dangerous_deserialization 파라미터가 제거됨
            # 파라미터 없이 시도
            try:
                self.vectorstore = FAISS.load_local(
                    str(self.index_path),
                    self.embeddings
                )
            except TypeError:
                # 구버전 호환성을 위해 allow_dangerous_deserialization 시도
                self.vectorstore = FAISS.load_local(
                    str(self.index_path),
                    self.embeddings,
                    allow_dangerous_deserialization=True
                )
            
            logger.info("✅ FAISS vector store loaded successfully")
            return self.vectorstore
        except Exception as e:
            logger.error(f"❌ Failed to load FAISS vector store: {e}")
            return None
    
    def get_document_count(self) -> int:
        """벡터 스토어의 문서 개수 반환"""
        if not self.vectorstore:
            return 0
        
        try:
            # FAISS는 index.ntotal으로 문서 개수 확인
            return self.vectorstore.index.ntotal
        except:
            return 0
    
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
            loaded = self.load_vectorstore()
            if not loaded:
                logger.warning("⚠️  Vector store not available for search")
                return []
        
        # 더 많은 후보 검색 (필터링 전)
        search_k = min(k * 2, 25)  # 필터링을 위해 더 많이 검색
        
        # FAISS similarity_search_with_score
        results_with_score = self.vectorstore.similarity_search_with_score(query, k=search_k)
        
        # 점수 로깅
        if results_with_score:
            scores = [score for _, score in results_with_score]
            logger.info(f"🔍 Search scores: min={min(scores):.3f}, max={max(scores):.3f}, avg={sum(scores)/len(scores):.3f}")
        
        # 유사도 점수로 정렬 (낮을수록 유사 - FAISS는 거리 기반)
        sorted_results = sorted(results_with_score, key=lambda x: x[1])
        
        # 상위 k개 결과 선택 (유사도 임계값 1.0 이하 - 엄격한 필터링)
        # FAISS는 L2 거리를 사용하므로 값이 작을수록 유사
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
