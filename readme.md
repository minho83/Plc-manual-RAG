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
│   ├── document_loader.py   # PDF 로더
│   ├── vector_store.py      # ChromaDB 벡터 스토어
│   └── openai_chat.py       # OpenAI GPT 통합
├── templates/
│   └── index.html           # 웹 UI
├── data/
│   └── manuals/             # PDF 파일 저장
├── vectordb/                # 벡터 DB 저장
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

### utils/document_loader.py

PDF 매뉴얼 로딩 및 청크 분할:
- `load_pdfs()` - PDF 파일 로드
- `split_documents()` - 문서를 청크로 분할 (chunk_size=1000)

### utils/vector_store.py

ChromaDB 벡터 스토어 관리:
- `create_vectorstore()` - 벡터 DB 생성
- `load_vectorstore()` - 기존 DB 로드
- `search()` - 유사도 검색

임베딩 모델: `sentence-transformers/paraphrase-multilingual-MiniLM-L12-v2`

### utils/openai_chat.py

OpenAI GPT 통합:
- `generate_answer()` - 검색 결과를 기반으로 GPT 답변 생성
- 모델: `gpt-3.5-turbo` (또는 `gpt-4`)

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

### 벡터 DB 재생성
```bash
# 기존 DB 삭제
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

## 📊 성능 최적화

### GPT-4 사용 (더 정확한 답변)

`utils/openai_chat.py` 수정:
```python
self.model = "gpt-4"  # gpt-3.5-turbo에서 변경
```

### 검색 결과 개수 조정

`api/main.py`에서:
```python
# 더 많은 컨텍스트
results = vector_store.search(request.question, k=5)

# 더 빠른 응답
results = vector_store.search(request.question, k=2)
```

### 청크 크기 조정

`utils/document_loader.py`:
```python
# 더 세밀한 검색
chunk_size=500, chunk_overlap=100

# 더 넓은 컨텍스트
chunk_size=2000, chunk_overlap=400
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
- ChromaDB
- OpenAI
- Sentence Transformers