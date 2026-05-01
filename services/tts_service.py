import asyncio
import dashscope
from dashscope.audio.tts import SpeechSynthesizer
from backendApp.core.config import settings
from backendApp.core.logger import logger

dashscope.api_key = settings.DASHSCOPE_API_KEY

class TTSService:
    def __init__(self):
        self.default_voice = "sambert-zhixia-v1"

    def get_model_name(self, voice_id: str) -> str:
        logger.debug(f"Selecting model for voice_id: {voice_id}")
        
        # Mapping for human-readable or legacy IDs
        voice_mapping = {
            "阳光-知详": "zhixiao",
            "暖男-知楠": "zhinan",
            "甜美-知雅": "zhiya",
            "zhixia": "zhixiao"
        }
        
        target_id = voice_mapping.get(voice_id, voice_id)
        
        if not target_id:
            model = "sambert-zhixiao-v1"
        elif not target_id.startswith("sambert-") and not target_id.startswith("cosyvoice-"):
            model = f"sambert-{target_id}-v1"
        else:
            model = target_id
            
        logger.debug(f"Model selected: {model}")
        return model

    async def synthesize_stream(self, text: str, voice_id: str = None):
        """合成并返回 MP3 块流"""
        from backendApp.core.logger import logger
        if not text or not text.strip():
            logger.warning("Empty text provided for synthesis")
            return
            
        model = self.get_model_name(voice_id)
        logger.info(f"Starting TTS synthesis with model {model} for text: {text[:20]}...")
        
        def _start_tts():
            from backendApp.core.logger import logger
            try:
                result = SpeechSynthesizer.call(
                    model=model,
                    text=text,
                    sample_rate=16000,
                    format='mp3'
                )
                if result.get_audio_data() is not None:
                    logger.debug(f"Synthesis successful, received {len(result.get_audio_data())} bytes")
                    return result.get_audio_data()
                else:
                    # DashScope result objects sometimes have status_code and message
                    error_msg = f"DashScope Error: status_code={getattr(result, 'status_code', 'N/A')}, message={getattr(result, 'message', 'No message available')}"
                    logger.error(error_msg)
                    return None
            except Exception as e:
                logger.exception(f"Unexpected exception in DashScope SDK: {e}")
                return None

        # Run the TTS call in a separate thread so it doesn't block the event loop
        audio_data = await asyncio.to_thread(_start_tts)
        
        if audio_data is None:
            logger.error(f"TTS synthesis failed for model {model}")
            raise Exception("Alibaba Cloud TTS synthesis failed or returned no data.")
        
        # Yield data in chunks
        chunk_size = 4096
        total_size = len(audio_data)
        logger.debug(f"Streaming {total_size} bytes of audio in {chunk_size} byte chunks")
        
        for i in range(0, total_size, chunk_size):
            yield audio_data[i:i+chunk_size]
            await asyncio.sleep(0.01)
        logger.info(f"Finished streaming audio for model {model}")

