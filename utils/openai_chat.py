"""
OpenAI GPT를 활용한 RAG 답변 생성
"""
import os
from openai import OpenAI
from typing import List
import logging
from dotenv import load_dotenv

load_dotenv()
logger = logging.getLogger(__name__)

class OpenAIChat:
    def __init__(self, model: str = "gpt-3.5-turbo"):
        api_key = os.getenv("OPENAI_API_KEY")
        if not api_key:
            raise ValueError("OPENAI_API_KEY not found in .env file")
        
        self.client = OpenAI(api_key=api_key)
        self.model = model
        logger.info(f"✅ OpenAI client initialized with model: {model}")
    
    def generate_answer(self, question: str, contexts: List[dict]) -> str:
        """
        검색된 문서 컨텍스트를 기반으로 GPT 답변 생성
        
        Args:
            question: 사용자 질문
            contexts: 검색된 문서 조각들 [{"content": "...", "source": "...", "page": ...}]
        
        Returns:
            GPT가 생성한 답변
        """
        # 컨텍스트 구성
        context_text = "\n\n".join([
            f"[문서 {i+1}] {ctx['source']} (페이지 {ctx.get('page', 'N/A')})\n{ctx['content']}"
            for i, ctx in enumerate(contexts)
        ])
        
        # 프롬프트 생성
        system_prompt = """당신은 PLC 및 제어기기 매뉴얼 전문가입니다.
주어진 매뉴얼 내용을 바탕으로 사용자의 질문에 정확하고 상세하게 답변하세요.

답변 규칙:
1. 반드시 제공된 매뉴얼 내용만 사용하세요. 절대 추측하거나 일반적인 지식을 사용하지 마세요.
2. 매뉴얼에 명확히 나와있는 정보만 답변하세요.
3. 확실하지 않거나 매뉴얼에 없는 내용은 "제공된 매뉴얼에서 해당 정보를 찾을 수 없습니다"라고만 답하세요.
4. 답변은 한국어로 명확하게 작성하세요.
5. 구체적인 단계나 설정값이 있으면 상세히 설명하세요.
6. 어떤 매뉴얼의 몇 페이지를 참고했는지 반드시 명시하세요.
7. 절대 매뉴얼에 없는 내용을 만들어내지 마세요.
"""
        
        user_prompt = f"""다음은 PLC 매뉴얼에서 검색된 내용입니다:

{context_text}

질문: {question}

위 매뉴얼 내용을 바탕으로 질문에 답변해주세요."""

        try:
            response = self.client.chat.completions.create(
                model=self.model,
                messages=[
                    {"role": "system", "content": system_prompt},
                    {"role": "user", "content": user_prompt}
                ],
                temperature=0.3,  # 창의성 낮춤 (정확한 답변 위해)
                max_tokens=1500
            )
            
            answer = response.choices[0].message.content
            logger.info(f"✅ Generated answer (tokens: {response.usage.total_tokens})")
            
            return answer
            
        except Exception as e:
            logger.error(f"❌ OpenAI API error: {e}")
            raise
