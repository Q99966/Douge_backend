import asyncio
import os
import dashscope
from dashscope.audio.asr import Recognition, RecognitionCallback, RecognitionResult
from backendApp.core.config import settings
from backendApp.core.logger import logger
import certifi

class ASRCallback(RecognitionCallback):
    def __init__(self):
        self.text = ""
        self.error_message = None

    def on_event(self, result: RecognitionResult) -> None:
        # Use global logger directly to avoid stale reference issues
        from backendApp.core.logger import logger
        logger.debug(f"ASR Event received: {result.status_code}, {result.message}, Sentences: {result.get_sentence()}")
        sentences = result.get_sentence()
        if sentences:
            if isinstance(sentences, list):
                self.text = "".join([s.get('text', '') for s in sentences])
            elif isinstance(sentences, dict):
                self.text = sentences.get('text', '')

    def on_complete(self) -> None:
        from backendApp.core.logger import logger
        logger.debug(f"ASR Recognition completed. Final accumulated text: {self.text}")

    def on_error(self, result: RecognitionResult) -> None:
        from backendApp.core.logger import logger
        self.error_message = result.message
        logger.error(f"ASR Recognition error: {result.message} (status_code: {result.status_code})")

class ASRService:
    def __init__(self):
        self.model = 'paraformer-realtime-v2'
        dashscope.api_key = settings.DASHSCOPE_API_KEY

    async def transcribe_audio(self, file_path: str) -> str:
        """
        Transcribes the given audio file using DashScope Paraformer.
        Runs in a separate thread to avoid blocking the event loop.
        """
        def _call_api():
            from backendApp.core.logger import logger
            # Determine format based on file extension
            file_ext = os.path.splitext(file_path)[1].lower()
            if file_ext == '.wav':
                audio_format = 'wav'
            elif file_ext == '.mp3':
                audio_format = 'mp3'
            elif file_ext in ['.m4a', '.aac']:
                audio_format = 'm4a'
            else:
                audio_format = 'pcm'
            
            logger.info(f"Starting ASR for {file_path} with format {audio_format}")
            
            callback = ASRCallback()
            recognition = Recognition(
                model=self.model,
                format=audio_format,
                sample_rate=16000,
                callback=callback
            )
            
            result = recognition.call(file_path)
            
            if result.status_code == 200:
                # Some versions return result via callback, others via result object
                # Paraformer-v1 .call() usually returns it in result.get_sentence()
                sentences = result.get_sentence()
                text = ""
                if isinstance(sentences, list):
                    text = "".join([s.get('text', '') for s in sentences])
                elif isinstance(sentences, dict):
                    text = sentences.get('text', '')
                
                # If text is empty from result, check callback
                if not text and callback.text:
                    text = callback.text
                
                final_text = text if text is not None else ""
                logger.info(f"ASR final result for {file_path}: '{final_text}'")
                return final_text
            else:
                raise Exception(f"ASR Failed: {result.message} (status_code: {result.status_code})")

        try:
            return await asyncio.to_thread(_call_api)
        except Exception as e:
            from backendApp.core.logger import logger
            logger.error(f"Error in transcribe_audio: {e}")
            raise
