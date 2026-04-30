import asyncio
import os
import dashscope
from backendApp.core.config import settings
from backendApp.models.user import User

dashscope.api_key = settings.DASHSCOPE_API_KEY

class ASRService:
    def __init__(self):
        self.model = 'paraformer-v1'

    async def transcribe_audio(self, file_path: str) -> str:
        """
        Transcribes the given audio file using DashScope Paraformer.
        Runs in a separate thread to avoid blocking the event loop.
        """
        def _call_api():
            from dashscope.audio.asr import Recognition
            recognition = Recognition(model=self.model, format='pcm', sample_rate=16000)
            # You can also pass 'wav', 'mp3' etc. But the format might need to be explicitly set.
            # paraformer-v1 supports multiple formats automatically in many cases, or we can use auto.
            # actually dashscope's paraformer-v1 can take audio files directly.
            result = recognition.call(file_path)
            if result.status_code == 200:
                sentences = result.get_sentence()
                if isinstance(sentences, list):
                    return "".join([s.get('text', '') for s in sentences])
                elif isinstance(sentences, dict):
                    return sentences.get('text', '')
            else:
                raise Exception(f"ASR Failed: {result.message}")
            return ""

        return await asyncio.to_thread(_call_api)
