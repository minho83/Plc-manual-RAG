import sys
import os
from pathlib import Path

# 프로젝트 루트 경로 추가
project_root = Path(__file__).parent.parent
sys.path.insert(0, str(project_root))

from fastapi import FastAPI, HTTPException, UploadFile, File, Request, Query
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import HTMLResponse, FileResponse, Response
from fastapi.templating import Jinja2Templates
from pydantic import BaseModel
from typing import List
import logging
from datetime import datetime
import shutil
import subprocess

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
    top_k: int = 10  # 기술문서/카탈로그 최적화: 더 많은 검색 결과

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
        openai_chat = OpenAIChat(model="gpt-4")  # GPT-4 사용 (더 정확한 답변)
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
        count = vector_store.get_document_count()
        return {
            "document_count": count,
            "status": "ready",
            "openai_ready": openai_chat is not None
        }
    except Exception as e:
        logger.error(f"❌ Stats error: {e}")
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

@app.get("/manuals/view/{filename}")
async def view_manual(filename: str, page: int = Query(None, ge=1)):
    """PDF 매뉴얼 파일을 반환합니다. page 파라미터가 있으면 해당 페이지로 이동합니다."""
    # 보안: 경로 탐색 공격 방지
    if ".." in filename or "/" in filename or "\\" in filename:
        raise HTTPException(status_code=400, detail="Invalid filename")
    
    # 파일명이 PDF인지 확인
    if not filename.endswith('.pdf'):
        raise HTTPException(status_code=400, detail="Only PDF files are allowed")
    
    file_path = MANUAL_DIR / filename
    
    # 파일 존재 확인
    if not file_path.exists():
        raise HTTPException(status_code=404, detail="File not found")
    
    # 파일이 실제로 MANUAL_DIR 내에 있는지 확인 (심볼릭 링크 공격 방지)
    try:
        file_path.resolve().relative_to(MANUAL_DIR.resolve())
    except ValueError:
        raise HTTPException(status_code=403, detail="Access denied")
    
    # PDF 파일을 읽어서 반환 (브라우저에서 바로 보이도록)
    with open(file_path, "rb") as f:
        pdf_content = f.read()
    
    # Content-Disposition을 inline으로 설정하여 브라우저에서 바로 표시
    headers = {
        "Content-Disposition": f"inline; filename=\"{filename}\""
    }
    
    # 페이지 번호가 있으면 URL fragment로 전달 (브라우저가 처리)
    response = Response(
        content=pdf_content,
        media_type="application/pdf",
        headers=headers
    )
    
    return response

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

@app.post("/server/restart")
async def restart_server():
    """서버를 재시작합니다. systemd 서비스인 경우 systemctl restart를 실행합니다."""
    try:
        systemctl_path = shutil.which("systemctl") or "/bin/systemctl"
        sudo_path = shutil.which("sudo") or "/usr/bin/sudo"
        
        # 방법 1: systemctl --user 시도 (user 서비스인 경우)
        logger.info("🔄 Attempting restart via systemctl --user...")
        result1 = subprocess.run(
            [systemctl_path, "--user", "restart", "plc-rag"],
            capture_output=True,
            text=True,
            timeout=10,
            env=os.environ.copy()
        )
        
        if result1.returncode == 0:
            logger.info("✅ Server restart command executed successfully (user service)")
            return {
                "status": "success",
                "message": "서버 재시작 명령이 실행되었습니다. 잠시 후 페이지를 새로고침하세요."
            }
        
        # 방법 2: sudo systemctl 시도 (system 서비스인 경우)
        logger.info("🔄 Attempting restart via sudo systemctl...")
        result2 = subprocess.run(
            [sudo_path, "-n", systemctl_path, "restart", "plc-rag"],
            capture_output=True,
            text=True,
            timeout=10,
            env=os.environ.copy()
        )
        
        if result2.returncode == 0:
            logger.info("✅ Server restart command executed successfully (system service)")
            return {
                "status": "success",
                "message": "서버 재시작 명령이 실행되었습니다. 잠시 후 페이지를 새로고침하세요."
            }
        
        # 방법 3: 직접 systemctl 시도 (현재 사용자가 권한이 있는 경우)
        logger.info("🔄 Attempting restart via systemctl (no sudo)...")
        result3 = subprocess.run(
            [systemctl_path, "restart", "plc-rag"],
            capture_output=True,
            text=True,
            timeout=10,
            env=os.environ.copy()
        )
        
        if result3.returncode == 0:
            logger.info("✅ Server restart command executed successfully (direct)")
            return {
                "status": "success",
                "message": "서버 재시작 명령이 실행되었습니다. 잠시 후 페이지를 새로고침하세요."
            }
        
        # 모든 방법 실패
        error_msg = f"재시작 실패:\n"
        if result1.stderr:
            error_msg += f"- systemctl --user: {result1.stderr.strip()}\n"
        if result2.stderr:
            error_msg += f"- sudo systemctl: {result2.stderr.strip()}\n"
        if result3.stderr:
            error_msg += f"- systemctl: {result3.stderr.strip()}\n"
        
        logger.warning(f"⚠️  Restart failed: {error_msg}")
        return {
            "status": "error",
            "message": f"{error_msg}SSH로 직접 재시작하거나 sudoers 설정을 확인해주세요."
        }
        
    except subprocess.TimeoutExpired:
        logger.error("❌ Restart command timeout")
        return {
            "status": "error",
            "message": "재시작 명령이 시간 초과되었습니다."
        }
    except Exception as e:
        logger.error(f"❌ Restart error: {e}")
        return {
            "status": "error",
            "message": f"재시작 중 오류 발생: {str(e)}"
        }

@app.post("/server/stop")
async def stop_server():
    """서버를 중지합니다. systemd 서비스인 경우 systemctl stop을 실행합니다."""
    try:
        systemctl_path = shutil.which("systemctl") or "/bin/systemctl"
        sudo_path = shutil.which("sudo") or "/usr/bin/sudo"
        
        # 방법 1: systemctl --user 시도 (user 서비스인 경우)
        logger.info("🛑 Attempting stop via systemctl --user...")
        result1 = subprocess.run(
            [systemctl_path, "--user", "stop", "plc-rag"],
            capture_output=True,
            text=True,
            timeout=10,
            env=os.environ.copy()
        )
        
        if result1.returncode == 0:
            logger.info("✅ Server stop command executed successfully (user service)")
            return {
                "status": "success",
                "message": "서버가 중지되었습니다."
            }
        
        # 방법 2: sudo systemctl 시도 (system 서비스인 경우)
        logger.info("🛑 Attempting stop via sudo systemctl...")
        result2 = subprocess.run(
            [sudo_path, "-n", systemctl_path, "stop", "plc-rag"],
            capture_output=True,
            text=True,
            timeout=10,
            env=os.environ.copy()
        )
        
        if result2.returncode == 0:
            logger.info("✅ Server stop command executed successfully (system service)")
            return {
                "status": "success",
                "message": "서버가 중지되었습니다."
            }
        
        # 방법 3: 직접 systemctl 시도 (현재 사용자가 권한이 있는 경우)
        logger.info("🛑 Attempting stop via systemctl (no sudo)...")
        result3 = subprocess.run(
            [systemctl_path, "stop", "plc-rag"],
            capture_output=True,
            text=True,
            timeout=10,
            env=os.environ.copy()
        )
        
        if result3.returncode == 0:
            logger.info("✅ Server stop command executed successfully (direct)")
            return {
                "status": "success",
                "message": "서버가 중지되었습니다."
            }
        
        # 모든 방법 실패
        error_msg = f"중지 실패:\n"
        if result1.stderr:
            error_msg += f"- systemctl --user: {result1.stderr.strip()}\n"
        if result2.stderr:
            error_msg += f"- sudo systemctl: {result2.stderr.strip()}\n"
        if result3.stderr:
            error_msg += f"- systemctl: {result3.stderr.strip()}\n"
        
        logger.warning(f"⚠️  Stop failed: {error_msg}")
        return {
            "status": "error",
            "message": f"{error_msg}SSH로 직접 중지하거나 sudoers 설정을 확인해주세요."
        }
        
    except subprocess.TimeoutExpired:
        logger.error("❌ Stop command timeout")
        return {
            "status": "error",
            "message": "중지 명령이 시간 초과되었습니다."
        }
    except Exception as e:
        logger.error(f"❌ Stop error: {e}")
        return {
            "status": "error",
            "message": f"중지 중 오류 발생: {str(e)}"
        }

if __name__ == "__main__":
    import uvicorn
    uvicorn.run(app, host="0.0.0.0", port=8000, log_level="info")
    