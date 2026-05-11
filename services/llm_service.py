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

    async def ask_stream(self, prompt: str, history: list = None, use_tts: bool = True):
        try:
            logger.info(f"LLM requesting stream (TTS: {use_tts}) with model {self.model}")
            
            if use_tts:
                # Prompt for Voice Mode: Plain text, natural, modal particles
                system_content = (
                    "你是一个亲切、阳光的AI助手豆哥。你的声音将被转换成语音，请用极其自然、口语化的语气回答。"
                    "多使用'呢'、'哦'、'呀'等语气词。在需要停顿的地方使用'...'。重要的词用叹号强调。"
                    "严禁使用Emoji表情，严禁输出任何Markdown标记（如加粗、代码块、标题等），保持纯文本输出。"
                )
            else:
                # Prompt for Text Mode: Structured, Markdown, emojis allowed
                system_content = (
                    "你是一个全能、专业的AI助手豆哥。请提供结构清晰、易于阅读的回答。"
                    "你可以使用 Markdown 格式（如标题、加粗、列表、代码块）来组织内容。可以适当使用 Emoji 增加亲和力。"
                )

            messages = [{"role": "system", "content": system_content}]
            
            # Add history if available
            if history:
                messages.extend(history)
            
            # Add current message
            messages.append({"role": "user", "content": prompt})

            response = await self.client.chat.completions.create(
                model=self.model,
                messages=messages,
                stream=True,
                max_tokens=4096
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
