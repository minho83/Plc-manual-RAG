# PLC 매뉴얼 RAG 시스템

PLC 및 제어기기 매뉴얼을 AI로 검색하는 시스템입니다.
PDF 매뉴얼을 업로드하면 자연어로 질문하고 GPT가 답변합니다.

## 🎯 주요 기능

- ✅ PDF 매뉴얼 업로드 (드래그 앤 드롭)
- ✅ 자동 인덱싱 (벡터 DB 변환)
- ✅ AI 검색 (OpenAI GPT 기반)
- ✅ 출처 표시 (파일명 + 페이지 번호)
- ✅ 웹 UI 관리 인터페이스
- ✅ 매뉴얼 삭제 및 재인덱싱

## 📁 프로젝트 구조
```
plc-manual-rag/
├── api/
│   └── main.py              # FastAPI 서버
├── utils/
│   ├── document_loader.py   # PDF 로더 (하이브리드)
│   ├── vector_store.py      # FAISS 벡터 스토어
│   └── openai_chat.py       # OpenAI GPT 통합
├── templates/
│   └── index.html           # 웹 UI
├── data/
│   └── manuals/             # PDF 파일 저장
├── vectordb/                # FAISS 벡터 DB 저장
│   └── faiss_index/         # FAISS 인덱스 파일 (index.faiss, index.pkl)
├── venv/                    # Python 가상환경
├── requirements.txt         # Python 패키지
├── .env                     # OpenAI API 키
└── README.md               # 이 파일
```

## 🚀 설치 및 실행

### 1. 사전 요구사항

- Ubuntu Server 22.04
- Python 3.12
- OpenAI API 키

### 2. 프로젝트 설치
```bash
# 1. 프로젝트 폴더 생성
cd ~
mkdir plc-manual-rag
cd plc-manual-rag

# 2. 폴더 구조 생성
mkdir -p api utils data/manuals vectordb models templates static

# 3. 가상환경 생성
python3 -m venv venv
source venv/bin/activate

# 4. 패키지 설치
pip install -r requirements.txt
```

### 3. 환경 설정
```bash
# .env 파일 생성
nano .env
```

`.env` 파일 내용:
```
OPENAI_API_KEY=sk-proj-xxxxxxxxxxxxxxxxxxxxxxxx
```

### 4. 서버 실행

#### 개발 모드 (수동 실행)
```bash
cd ~/plc-manual-rag
source venv/bin/activate
python api/main.py
```

#### 프로덕션 모드 (systemd 서비스)
```bash
# 서비스 파일 생성
sudo nano /etc/systemd/system/plc-rag.service
```

서비스 파일 내용:
```ini
[Unit]
Description=PLC Manual RAG Server
After=network.target

[Service]
Type=simple
User=autoflex
WorkingDirectory=/home/autoflex/plc-manual-rag
Environment="PATH=/home/autoflex/plc-manual-rag/venv/bin"
ExecStart=/home/autoflex/plc-manual-rag/venv/bin/python api/main.py
Restart=always
RestartSec=10

[Install]
WantedBy=multi-user.target
```

서비스 시작:
```bash
sudo systemctl daemon-reload
sudo systemctl enable plc-rag
sudo systemctl start plc-rag
sudo systemctl status plc-rag
```

## 🌐 접속

- **로컬**: http://192.168.0.3:8000
- **Tailscale**: http://100.81.74.26:8000

## 📝 requirements.txt
```txt
# FastAPI & Server
fastapi==0.104.1
uvicorn[standard]==0.24.0
python-multipart==0.0.6

# RAG Core
langchain==0.1.0
langchain-community==0.0.10
chromadb==0.4.18
sentence-transformers>=2.7.0

# Document Processing
pypdf==3.17.1
python-docx==1.1.0

# Utilities
python-dotenv==1.0.0
pandas==2.1.4
numpy==1.26.2

# Template
jinja2==3.1.2
aiofiles==23.2.1

# OpenAI
openai
```

## 🔧 기술 스택 요약 (기술문서/카탈로그 대량 처리 최적화)

### 현재 사용 중인 기술

| 항목 | 기술/모델 | 최적화 이유 |
|------|----------|------------|
| **PDF 추출** | 하이브리드 (PyPDFLoader + PyMuPDF) | 다양한 PDF 형식 지원, 이미지 기반 PDF도 처리 가능 |
| **청킹** | 400자 / 오버랩 80자 | 기술문서의 짧은 문장과 키워드 중심 구조에 최적화 |
| **임베딩 모델** | `intfloat/multilingual-e5-base` | 다국어 기술문서에 최적화된 고성능 임베딩 |
| **벡터 스토어** | FAISS | 대용량 메뉴얼 처리에 최적화, 수백만 벡터 처리 가능 |
| **AI 모델** | GPT-4 | 정확하고 상세한 기술 문서 답변 생성 |
| **Temperature** | 0.3 | 낮은 창의성으로 정확한 기술 정보 제공 |
| **검색 결과** | 10개 | 더 많은 컨텍스트로 정확한 답변 생성 |

### 성능 특성

- **대용량 처리**: FAISS로 수백만 개의 벡터 처리 가능
- **빠른 검색**: FAISS 인덱스 기반 고속 검색 (ChromaDB 대비 2-3배 빠름)
- **정확한 추출**: 하이브리드 PDF 추출로 다양한 PDF 형식 지원
- **세밀한 청킹**: 400자 청크로 정확한 키워드 매칭
- **할루시네이션 방지**: 검색된 문서만 사용, 매뉴얼에 없는 정보는 거부

## 📄 주요 파일 설명

### api/main.py

FastAPI 서버 메인 파일. 다음 엔드포인트 제공:
- `GET /` - 웹 UI
- `GET /health` - 헬스체크
- `GET /stats` - 통계 정보
- `GET /manuals/list` - 매뉴얼 목록
- `POST /manuals/upload` - 매뉴얼 업로드 및 인덱싱
- `DELETE /manuals/delete/{filename}` - 매뉴얼 삭제
- `POST /chat` - AI 검색
- `GET /manuals/view/{filename}` - PDF 뷰어 (새 창)
- `POST /server/restart` - 서버 재시작
- `POST /server/stop` - 서버 중지

### utils/document_loader.py

PDF 매뉴얼 로딩 및 청크 분할 (하이브리드 방식):
- `load_pdfs()` - PDF 파일 로드 (PyPDFLoader + PyMuPDF 하이브리드)
  - 먼저 PyPDFLoader 시도
  - 실패하거나 텍스트가 적으면 PyMuPDF로 자동 전환
  - 더 많은 텍스트를 추출한 방법 자동 선택
- `split_documents()` - 문서를 청크로 분할
  - **청크 크기**: 400자 (기술문서/카탈로그 최적화)
  - **오버랩**: 80자 (청크 크기의 20%)
  - **구분자**: 섹션(`\n\n\n`), 단락(`\n\n`), 문장(`. `, `。`) 단위로 세밀하게 분할
  - 빈 텍스트 청크 자동 필터링

### utils/vector_store.py

FAISS 벡터 스토어 관리 (대용량 데이터 최적화):
- `create_vectorstore()` - FAISS 벡터 DB 생성 및 저장
- `load_vectorstore()` - 기존 FAISS DB 로드
- `search()` - 유사도 검색 (기술문서 최적화)
- `get_document_count()` - 문서 개수 조회
- **임베딩 모델**: `intfloat/multilingual-e5-base` (다국어 최적화)
- **벡터 스토어**: FAISS (대용량 메뉴얼 처리에 최적화)
- **검색 설정**: 
  - 기본 검색 결과: 10개
  - 유사도 임계값: 1.0 (엄격한 필터링)
  - 부족 시 1.2까지 확장

### utils/openai_chat.py

OpenAI GPT 통합:
- `generate_answer()` - 검색 결과를 기반으로 GPT 답변 생성
- **AI 모델**: `gpt-4` (정확한 답변 생성)
- **Temperature**: 0.3 (낮은 창의성, 높은 정확도)
- **Max Tokens**: 1500
- **할루시네이션 방지**: "매뉴얼에 있는 정보만 사용" 명시적 지시

### templates/index.html

웹 UI 인터페이스:
- 매뉴얼 업로드 (드래그 앤 드롭)
- AI 채팅 인터페이스
- 매뉴얼 목록 및 삭제
- 실시간 통계

## 🔧 유지보수

### 서비스 관리
```bash
# 서비스 시작
sudo systemctl start plc-rag

# 서비스 중지
sudo systemctl stop plc-rag

# 서비스 재시작
sudo systemctl restart plc-rag

# 로그 확인
sudo journalctl -u plc-rag -f

# 상태 확인
sudo systemctl status plc-rag
```

### 수동 실행 (디버깅)
```bash
cd ~/plc-manual-rag
source venv/bin/activate
python api/main.py
```

### 백업
```bash
# 데이터 백업
tar -czf plc-rag-backup-$(date +%Y%m%d).tar.gz \
  data/manuals/ \
  vectordb/ \
  .env
```

## 💰 비용

### OpenAI API 비용

- **GPT-3.5-turbo**: 약 $0.001~0.005/질문
- **GPT-4**: 약 $0.03~0.05/질문

비용 확인: https://platform.openai.com/usage

### 예산 설정

Settings → Limits → Set monthly budget

## 🛠️ 문제 해결

### 서비스가 시작되지 않을 때
```bash
# 로그 확인
sudo journalctl -u plc-rag -n 50

# 권한 확인
ls -l /home/autoflex/plc-manual-rag/

# 가상환경 확인
source venv/bin/activate
which python
```

### OpenAI API 에러
```bash
# .env 파일 확인
cat .env

# API 키 테스트
curl https://api.openai.com/v1/models \
  -H "Authorization: Bearer $OPENAI_API_KEY"
```

### 벡터 DB 재생성 (FAISS)
```bash
# 기존 FAISS 인덱스 삭제
rm -rf vectordb/faiss_index/

# 또는 전체 벡터 DB 삭제
rm -rf vectordb/

# 웹 UI에서 매뉴얼 재업로드
```

## 🔐 보안

### 중요 파일 권한
```bash
# .env 파일 권한 설정
chmod 600 .env

# 소유자 확인
chown autoflex:autoflex .env
```

### 방화벽 설정 (선택)
```bash
# 로컬만 접속 허용
sudo ufw allow from 192.168.0.0/24 to any port 8000

# Tailscale만 접속 허용
sudo ufw allow from 100.64.0.0/10 to any port 8000
```

## 📊 성능 최적화 (현재 최적화 상태)

### 현재 최적화 설정

현재 시스템은 **기술문서/카탈로그 대량 처리**에 최적화되어 있습니다:

#### ✅ 이미 적용된 최적화

1. **FAISS 벡터 스토어**: 대용량 데이터 처리에 최적화
2. **하이브리드 PDF 추출**: 다양한 PDF 형식 지원
3. **세밀한 청킹 (400자)**: 기술문서의 키워드 중심 구조에 최적화
4. **GPT-4 모델**: 정확하고 상세한 답변 생성
5. **다국어 임베딩 (E5-base)**: 한국어/영어 기술문서 최적화
6. **10개 검색 결과**: 더 많은 컨텍스트로 정확한 답변

#### 🔧 추가 최적화 옵션 (필요 시)

**검색 결과 개수 조정** (`api/main.py`):
```python
# 더 많은 컨텍스트 (현재: 10개)
top_k: int = 15

# 더 빠른 응답
top_k: int = 5
```

**청크 크기 조정** (`utils/document_loader.py`):
```python
# 더 세밀한 검색 (현재: 400자)
chunk_size=300, chunk_overlap=60

# 더 넓은 컨텍스트
chunk_size=600, chunk_overlap=120
```

**임베딩 모델 변경** (`utils/vector_store.py`):
```python
# 더 빠른 모델 (현재: multilingual-e5-base)
model_name="sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2"

# 더 정확한 모델
model_name="intfloat/multilingual-e5-large"
```

## 📞 지원

문제가 발생하면 다음을 확인하세요:

1. 서비스 상태: `sudo systemctl status plc-rag`
2. 로그: `sudo journalctl -u plc-rag -f`
3. OpenAI API 잔액: https://platform.openai.com/usage
4. 디스크 공간: `df -h`

** 서버 재시작 명령 : sudo systemctl restart plc-rag
## 🎓 사용 팁

### 좋은 질문 예시
- ✅ "PLC 통신 설정 방법"
- ✅ "에러 코드 E001 해결 방법"
- ✅ "모터 제어 파라미터 설정"
- ✅ "초기 설정 절차"

### 효과적이지 않은 질문
- ❌ "안녕" (너무 일반적)
- ❌ "도와줘" (구체적이지 않음)

## 📈 향후 개선 사항

- [ ] 사용자 인증 추가
- [ ] 대화 히스토리 저장
- [ ] 다중 언어 지원
- [ ] PDF 외 문서 형식 지원 (DOCX, XLSX)
- [ ] 응답 품질 피드백 기능

## 📜 라이선스

이 프로젝트는 개인/기업 내부용으로 사용됩니다.

## 👤 작성자

- 시스템: N200 Linux PC
- 호스트: autoflexrag
- 사용자: autoflex
- 구축일: 2024

## 🙏 감사

- FastAPI
- LangChain
- FAISS (Facebook AI Similarity Search)
- OpenAI
- Sentence Transformers
- PyMuPDF