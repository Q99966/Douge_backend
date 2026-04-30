import asyncio
import dashscope
from dashscope.audio.tts import SpeechSynthesizer
from backendApp.core.config import settings

dashscope.api_key = settings.DASHSCOPE_API_KEY

class TTSService:
    def __init__(self):
        self.default_voice = "sambert-zhixia-v1"

    def get_model_name(self, voice_id: str) -> str:
        if not voice_id or voice_id == "zhixia":
            return "sambert-zhixiao-v1"
        # Ensure it has 'sambert-' prefix if it's a standard voice and doesn't already have one
        if not voice_id.startswith("sambert-") and not voice_id.startswith("cosyvoice-"):
            return f"sambert-{voice_id}-v1"
        return voice_id

    async def synthesize_stream(self, text: str, voice_id: str = None):
        """合成并返回 PCM 块流"""
        if not text or not text.strip():
            return
            
        model = self.get_model_name(voice_id)
        
        def _start_tts():
            try:
                result = SpeechSynthesizer.call(
                    model=model,
                    text=text,
                    sample_rate=16000,
                    format='pcm'
                )
                if result.get_audio_data() is not None:
                    return result.get_audio_data()
                else:
                    print("TTS Error: No audio data returned.")
                    return None
            except Exception as e:
                print(f"TTS exception: {e}")
                return None

        # Run the TTS call in a separate thread so it doesn't block the event loop
        audio_data = await asyncio.to_thread(_start_tts)
        
        if audio_data:
            # Yield data in chunks to simulate streaming behavior
            chunk_size = 8192
            for i in range(0, len(audio_data), chunk_size):
                yield audio_data[i:i+chunk_size]
                # Small sleep to let other coroutines run and actually stream
                await asyncio.sleep(0.01)

