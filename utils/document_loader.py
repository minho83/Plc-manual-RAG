"""
PDF 매뉴얼 로더 (하이브리드 방식: PyPDFLoader + PyMuPDF)
"""
import os
from typing import List
from pathlib import Path
from langchain_community.document_loaders import PyPDFLoader
from langchain.text_splitter import RecursiveCharacterTextSplitter
from langchain.schema import Document
import logging

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

# PyMuPDF (fitz) import
try:
    import fitz  # PyMuPDF
    PYMUPDF_AVAILABLE = True
except ImportError:
    PYMUPDF_AVAILABLE = False
    logger.warning("⚠️  PyMuPDF not available. Install with: pip install pymupdf")

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

class ManualLoader:
    def __init__(self, manual_dir: str = "data/manuals"):
        self.manual_dir = Path(manual_dir)
        self.manual_dir.mkdir(parents=True, exist_ok=True)
        
    def _load_with_pypdf(self, pdf_file: Path) -> List[Document]:
        """PyPDFLoader로 PDF 로드 (기본 방법)"""
        loader = PyPDFLoader(str(pdf_file))
        docs = loader.load()
        return docs
    
    def _load_with_pymupdf(self, pdf_file: Path) -> List[Document]:
        """PyMuPDF (fitz)로 PDF 로드 (더 강력한 추출)"""
        if not PYMUPDF_AVAILABLE:
            raise ImportError("PyMuPDF not available")
        
        docs = []
        pdf_document = fitz.open(str(pdf_file))
        
        for page_num in range(len(pdf_document)):
            page = pdf_document[page_num]
            text = page.get_text()
            
            # 빈 페이지 스킵
            if not text.strip():
                continue
            
            doc = Document(
                page_content=text,
                metadata={
                    'source_file': pdf_file.name,
                    'file_type': 'pdf',
                    'page': page_num
                }
            )
            docs.append(doc)
        
        pdf_document.close()
        return docs
    
    def load_pdfs(self) -> List[Document]:
        """
        PDF 매뉴얼 로드 (하이브리드 방식)
        - 먼저 PyPDFLoader 시도
        - 실패하거나 텍스트가 적으면 PyMuPDF 시도
        """
        logger.info(f"📂 Loading PDFs from {self.manual_dir}")
        
        pdf_files = list(self.manual_dir.glob("**/*.pdf"))
        logger.info(f"📄 Found {len(pdf_files)} PDF files")
        
        documents = []
        for pdf_file in pdf_files:
            docs = None
            method_used = None
            
            # 방법 1: PyPDFLoader 시도
            try:
                docs = self._load_with_pypdf(pdf_file)
                method_used = "PyPDFLoader"
                
                # 텍스트 추출량 확인
                total_text_length = sum(len(doc.page_content) for doc in docs)
                avg_text_per_page = total_text_length / len(docs) if docs else 0
                
                # 텍스트가 너무 적으면 PyMuPDF로 재시도
                if avg_text_per_page < 50 and PYMUPDF_AVAILABLE:
                    logger.info(f"🔄 {pdf_file.name}: 텍스트가 적어 PyMuPDF로 재시도...")
                    try:
                        docs_pymupdf = self._load_with_pymupdf(pdf_file)
                        total_text_pymupdf = sum(len(doc.page_content) for doc in docs_pymupdf)
                        avg_text_pymupdf = total_text_pymupdf / len(docs_pymupdf) if docs_pymupdf else 0
                        
                        # PyMuPDF가 더 많은 텍스트를 추출했으면 사용
                        if avg_text_pymupdf > avg_text_per_page * 1.5:
                            docs = docs_pymupdf
                            method_used = "PyMuPDF (fallback)"
                            logger.info(f"✅ PyMuPDF가 더 많은 텍스트 추출: {avg_text_pymupdf:.0f} vs {avg_text_per_page:.0f} chars/page")
                    except Exception as e2:
                        logger.warning(f"⚠️  PyMuPDF fallback failed: {e2}, using PyPDFLoader result")
                
            except Exception as e:
                logger.warning(f"⚠️  PyPDFLoader failed for {pdf_file.name}: {e}")
                
                # 방법 2: PyMuPDF로 재시도
                if PYMUPDF_AVAILABLE:
                    try:
                        docs = self._load_with_pymupdf(pdf_file)
                        method_used = "PyMuPDF (fallback)"
                        logger.info(f"✅ PyMuPDF fallback successful for {pdf_file.name}")
                    except Exception as e2:
                        logger.error(f"❌ Both methods failed for {pdf_file.name}: PyPDF={e}, PyMuPDF={e2}")
                        continue
                else:
                    logger.error(f"❌ Error loading {pdf_file.name}: {e}")
                    continue
            
            if docs:
                # 메타데이터 보정
                total_text_length = 0
                for doc in docs:
                    doc.metadata['source_file'] = pdf_file.name
                    doc.metadata['file_type'] = 'pdf'
                    if 'page' not in doc.metadata:
                        # 페이지 번호가 없으면 인덱스 사용
                        doc.metadata['page'] = docs.index(doc)
                    total_text_length += len(doc.page_content)
                
                documents.extend(docs)
                avg_text_per_page = total_text_length / len(docs) if docs else 0
                logger.info(f"✅ Loaded: {pdf_file.name} ({len(docs)} pages, avg {avg_text_per_page:.0f} chars/page, method: {method_used})")
                
                # 텍스트가 여전히 적으면 경고
                if avg_text_per_page < 50:
                    logger.warning(f"⚠️  {pdf_file.name}: 텍스트가 매우 적습니다. 이미지 기반 PDF일 수 있습니다.")
        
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
