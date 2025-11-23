import sys
import os
from pathlib import Path

# 프로젝트 루트 경로 추가
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from fastapi import FastAPI, HTTPException, UploadFile, File, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from typing import List
import logging
from datetime import datetime
import shutil

from utils.vector_store import VectorStore
from utils.document_loader import ManualLoader
from utils.openai_chat import OpenAIChat

logging.basicConfig(level=logging.INFO)
logger = logging.getLogger(__name__)

app = FastAPI(title="PLC Manual RAG Server", version="2.0.0")

app.add_middleware(
    CORSMiddleware,
    allow_origins=["*"],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

templates = Jinja2Templates(directory="templates")

vector_store = None
openai_chat = None
MANUAL_DIR = Path("data/manuals")
MANUAL_DIR.mkdir(parents=True, exist_ok=True)

class QueryRequest(BaseModel):
    question: str
    top_k: int = 3

class ChatResponse(BaseModel):
    answer: str
    sources: List[dict]

@app.on_event("startup")
async def startup_event():
    global vector_store, openai_chat
    logger.info("🚀 Server Starting...")
    
    try:
        vector_store = VectorStore()
        vector_store.load_vectorstore()
        logger.info("✅ Vector store loaded")
    except Exception as e:
        logger.warning(f"⚠️  No vector store: {e}")
        vector_store = VectorStore()
    
    # OpenAI 초기화
    try:
        openai_chat = OpenAIChat(model="gpt-3.5-turbo")  # 또는 "gpt-4"
        logger.info("✅ OpenAI chat initialized")
    except Exception as e:
        logger.error(f"❌ OpenAI initialization failed: {e}")
        openai_chat = None

@app.get("/", response_class=HTMLResponse)
async def root(request: Request):
    return templates.TemplateResponse("index.html", {"request": request})

@app.get("/health")
async def health():
    return {
        "status": "healthy",
        "timestamp": datetime.now().isoformat(),
        "openai_ready": openai_chat is not None
    }

@app.get("/stats")
async def get_stats():
    if not vector_store or not vector_store.vectorstore:
        return {"document_count": 0, "status": "not_initialized"}
    
    try:
        collection = vector_store.vectorstore._collection
        count = collection.count()
        return {
            "document_count": count,
            "status": "ready",
            "openai_ready": openai_chat is not None
        }
    except:
        return {"document_count": 0, "status": "error"}

@app.get("/manuals/list")
async def list_manuals():
    manuals = []
    for pdf_file in MANUAL_DIR.glob("**/*.pdf"):
        stat = pdf_file.stat()
        manuals.append({
            "name": pdf_file.name,
            "size": stat.st_size,
            "uploaded": datetime.fromtimestamp(stat.st_mtime).isoformat()
        })
    
    return {"manuals": manuals, "count": len(manuals)}

@app.post("/manuals/upload")
async def upload_manuals(files: List[UploadFile] = File(...)):
    uploaded_files = []
    
    for file in files:
        if not file.filename.endswith('.pdf'):
            continue
            
        file_path = MANUAL_DIR / file.filename
        
        with open(file_path, "wb") as buffer:
            shutil.copyfileobj(file.file, buffer)
        
        uploaded_files.append(file.filename)
        logger.info(f"✅ Saved: {file.filename}")
    
    if not uploaded_files:
        raise HTTPException(status_code=400, detail="No valid PDF files")
    
    # 인덱싱
    logger.info("🔄 Indexing...")
    
    loader = ManualLoader(manual_dir=str(MANUAL_DIR))
    documents = loader.load_pdfs()
    chunks = loader.split_documents(documents)
    
    global vector_store
    vector_store = VectorStore()
    vector_store.create_vectorstore(chunks)
    
    logger.info("✅ Indexing done!")
    
    return {
        "status": "success",
        "uploaded_count": len(uploaded_files),
        "uploaded_files": uploaded_files,
        "total_chunks": len(chunks)
    }

@app.delete("/manuals/delete/{filename}")
async def delete_manual(filename: str):
    file_path = MANUAL_DIR / filename
    
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    file_path.unlink()
    logger.info(f"🗑️  Deleted: {filename}")
    
    # 재인덱싱
    loader = ManualLoader(manual_dir=str(MANUAL_DIR))
    documents = loader.load_pdfs()
    
    if documents:
        chunks = loader.split_documents(documents)
        
        global vector_store
        vector_store = VectorStore()
        vector_store.create_vectorstore(chunks)
    
    return {"status": "success"}

@app.post("/chat", response_model=ChatResponse)
async def chat(request: QueryRequest):
    if not vector_store or not vector_store.vectorstore:
        raise HTTPException(
            status_code=503,
            detail="Vector store not initialized. Please upload manuals first."
        )
    
    if not openai_chat:
        raise HTTPException(
            status_code=503,
            detail="OpenAI not initialized. Check OPENAI_API_KEY in .env file."
        )
    
    logger.info(f"💬 Question: {request.question}")
    
    # 1. 벡터 검색
    results = vector_store.search(request.question, k=request.top_k)
    
    if not results:
        return ChatResponse(
            answer="관련 정보를 찾을 수 없습니다. 매뉴얼을 업로드했는지 확인해주세요.",
            sources=[]
        )
    
    # 2. 컨텍스트 준비
    contexts = []
    sources = []
    
    for doc in results:
        source_file = doc.metadata.get('source_file', 'Unknown')
        page = doc.metadata.get('page', 'N/A')
        content = doc.page_content
        
        contexts.append({
            "content": content,
            "source": source_file,
            "page": page
        })
        
        sources.append({
            "source": source_file,
            "page": page,
            "preview": content[:200] + "..."
        })
    
    # 3. OpenAI로 답변 생성
    try:
        answer = openai_chat.generate_answer(request.question, contexts)
        logger.info(f"✅ Answer generated successfully")
    except Exception as e:
        logger.error(f"❌ OpenAI error: {e}")
        raise HTTPException(status_code=500, detail=f"OpenAI API error: {str(e)}")
    
    return ChatResponse(answer=answer, sources=sources)

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
    