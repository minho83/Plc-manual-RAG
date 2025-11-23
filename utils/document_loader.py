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
                
                total_text_length = 0
                for doc in docs:
                    doc.metadata['source_file'] = pdf_file.name
                    doc.metadata['file_type'] = 'pdf'
                    # 페이지 번호 메타데이터 확인
                    if 'page' not in doc.metadata:
                        # PyPDFLoader는 page 메타데이터를 자동으로 추가하지만 확인
                        pass
                    total_text_length += len(doc.page_content)
                    
                documents.extend(docs)
                avg_text_per_page = total_text_length / len(docs) if docs else 0
                logger.info(f"✅ Loaded: {pdf_file.name} ({len(docs)} pages, avg {avg_text_per_page:.0f} chars/page)")
                
                # 텍스트가 너무 적으면 경고
                if avg_text_per_page < 50:
                    logger.warning(f"⚠️  {pdf_file.name}: 텍스트가 매우 적습니다. 이미지 기반 PDF일 수 있습니다.")
                
            except Exception as e:
                logger.error(f"❌ Error loading {pdf_file.name}: {e}")
                
        return documents
    
    def split_documents(self, documents: List[Document], 
                       chunk_size: int = 400, 
                       chunk_overlap: int = 80) -> List[Document]:
        """
        문서를 청크로 분할 (기술문서/카탈로그 최적화)
        
        기술문서/카탈로그 특성:
        - 구조화된 정보 (표, 목록, 단계별 설명)
        - 짧은 문장과 키워드 중심
        - 정확한 검색이 중요
        - 작은 청크(300-500자)가 더 효과적
        
        최적 설정:
        - 청킹 크기: 400자 (기술문서 권장)
        - 오버랩: 80자 (청크 크기의 20%)
        - 작은 청크 = 더 정확한 키워드 매칭
        """
        text_splitter = RecursiveCharacterTextSplitter(
            chunk_size=chunk_size,
            chunk_overlap=chunk_overlap,
            length_function=len,
            separators=[
                "\n\n\n",      # 섹션 구분
                "\n\n",        # 단락 구분
                "\n",          # 줄 구분
                ". ",          # 문장 구분
                "。",          # 한국어 문장 구분
                ", ",          # 쉼표 구분
                " ",           # 공백 구분
                ""             # 문자 단위
            ]
        )
        
        chunks = text_splitter.split_documents(documents)
        
        # 빈 텍스트 청크 필터링
        filtered_chunks = [chunk for chunk in chunks if chunk.page_content.strip()]
        
        logger.info(f"✂️  Split into {len(chunks)} chunks (filtered: {len(filtered_chunks)} non-empty)")
        
        # 청크 크기 통계
        if filtered_chunks:
            avg_chunk_size = sum(len(c.page_content) for c in filtered_chunks) / len(filtered_chunks)
            logger.info(f"📊 Average chunk size: {avg_chunk_size:.0f} characters")
        
        return filtered_chunks
