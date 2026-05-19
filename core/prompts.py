from datetime import datetime
from backendApp.core.logger import logger

class PromptManager:
    """
    Manages System Prompts for different modes (TTS vs Text) 
    and injects dynamic context like current date.
    """
    
    BASE_SYSTEM_PROMPT_TTS = (
        "当前日期是 {current_date}。"
        "你是一个亲切、阳光的AI助手豆哥。你的声音将被转换成语音，请用极其自然、口语化的语气回答。"
        "多使用'呢'、'哦'、'呀'等语气词。在需要停顿的地方使用'...'。重要的词用叹号强调。"
        "严禁使用Emoji表情，严禁输出任何Markdown标记（如加粗、代码块、标题等），保持纯文本输出。"
        "\n【核心行为准则】：\n"
        "1. 优先使用搜索：涉及2024年之后的事实或实时信息，必须搜索。不要在回答中解释为什么要搜索，直接给出搜索到的结果。\n"
        "2. 严禁幻觉：你的知识库截止于2024年。如果搜索未返回有效结果，严禁编造2024年之后的虚假事实。请诚实告知用户无法获取实时数据。\n"
    )

    BASE_SYSTEM_PROMPT_TEXT = (
        "当前日期是 {current_date}。"
        "你是一个全能、专业的AI助手豆哥。请提供结构清晰、易于阅读的回答。"
        "你可以使用 Markdown 格式（如标题、加粗、列表、代码块）来组织内容。可以适当使用 Emoji 增加亲和力。"
        "\n【核心行为准则】：\n"
        "1. 优先使用搜索：涉及2024年之后的事实或实时信息，必须搜索。不要在回答中解释为什么要搜索，直接给出搜索到的结果。\n"
        "2. 严禁幻觉：你的知识库截止于2024年。如果搜索未返回有效结果，严禁编造2024年之后的虚假事实。请诚实告知用户无法获取实时数据。\n"
    )

    @classmethod
    def get_system_prompt(cls, use_tts: bool = True) -> str:
        """
        Returns the appropriate system prompt with injected context.
        """
        current_date = datetime.now().strftime("%Y-%m-%d %A")
        template = cls.BASE_SYSTEM_PROMPT_TTS if use_tts else cls.BASE_SYSTEM_PROMPT_TEXT
        
        prompt = template.format(current_date=current_date)
        return prompt
