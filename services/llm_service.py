import re
from openai import AsyncOpenAI
from backendApp.core.config import settings
from backendApp.core.logger import logger
import httpx

class LLMService:
    def __init__(self):
        self.client = AsyncOpenAI(
            http_client=httpx.AsyncClient(verify=False),
            api_key=settings.DASHSCOPE_API_KEY,
            base_url="https://dashscope.aliyuncs.com/compatible-mode/v1"
        )
        self.model = settings.LLM_MODEL_NAME

    def _clean_text(self, text: str) -> str:
        if not text:
            return ""
        # Remove emojis and special characters if necessary, keeping it simple for now
        text = re.sub(r'[\U00010000-\U0010ffff]', '', text)
        return text.strip()

    async def ask_stream(self, prompt: str, history: list = None):
        try:
            logger.info(f"LLM requesting stream with model {self.model} for prompt: {prompt[:30]}...")
            messages = [
                {"role": "system", "content": "你是一个友好的AI助手豆哥。请用简洁、亲切的语言回答用户。严禁使用Emoji表情。"}
            ]
            
            # Add history if available
            if history:
                messages.extend(history)
            
            # Add current message
            messages.append({"role": "user", "content": prompt})

            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                stream=True,
                max_tokens=512
            )
            
            buffer = ""
            is_first_chunk = True
            chunk_count = 0
            # 定义首句标点，遇到这些符号立即推送，减少首包延迟
            punctuations = {"，", "。", "！", "？", ",", ".", "!", "?", "\n"}
            
            async for chunk in response:
                if chunk.choices and chunk.choices[0].delta.content:
                    content = chunk.choices[0].delta.content
                    buffer += content
                    chunk_count += 1
                    
                    # 如果是第一句话，或者buffer累积到一定长度，寻找标点进行切割推送
                    if is_first_chunk:
                        for char in buffer:
                            if char in punctuations:
                                yield buffer
                                buffer = ""
                                is_first_chunk = False
                                break
                    else:
                        # 后续内容：每攒够几个字或者遇到标点就推送，保证平滑
                        if len(buffer) >= 5 or any(p in buffer for p in punctuations):
                            yield buffer
                            buffer = ""
            
            # 推送剩余内容
            if buffer:
                yield buffer
            logger.info(f"LLM stream complete. Total chunks received: {chunk_count}")

        except Exception as e:
            logger.error(f"LLM Request Error: {e}")
            yield "对不起，我现在有点忙，请稍后再试。"
