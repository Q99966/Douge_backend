import asyncio
import dashscope
from dashscope.audio.tts_v2 import SpeechSynthesizer, ResultCallback, AudioFormat
from backendApp.core.config import settings
import base64

dashscope.api_key = settings.DASHSCOPE_API_KEY

class TTSStreamingCallback(ResultCallback):
    def __init__(self, queue: asyncio.Queue):
        self._queue = queue
        # Capture the main event loop to use in callbacks from background threads
        try:
            self._loop = asyncio.get_running_loop()
        except RuntimeError:
            self._loop = asyncio.get_event_loop()

    def on_open(self):
        from backendApp.core.logger import logger
        logger.debug("TTS v2 stream connection opened")

    def on_complete(self):
        from backendApp.core.logger import logger
        logger.debug("TTS v2 stream synthesis complete")
        # Put None to signal the end of the audio stream
        self._loop.call_soon_threadsafe(self._queue.put_nowait, None)

    def on_data(self, data: bytes):
        # Put raw PCM bytes into the queue safely from background thread
        self._loop.call_soon_threadsafe(self._queue.put_nowait, data)

    def on_error(self, message: str):
        from backendApp.core.logger import logger
        logger.error(f"TTS v2 stream error: {message}")
        self._loop.call_soon_threadsafe(self._queue.put_nowait, None)

class TTSService:
    def __init__(self):
        # Modern high-quality voices for tts_v2
        # Mapping technical IDs to cosyvoice presets
        self._voice_mapping = {
            "zhixiao": "longxiaochun",
            "zhinan": "longwan", 
            "zhiya": "longjia",
            "zhiru": "longhui",
            "zhichu": "longtong",
            "zhiwei": "longlaoshi",
        }

    def get_voice_info(self, voice_id: str):
        voice = self._voice_mapping.get(voice_id, "longxiaochun")
        return 'cosyvoice-v1', voice

    def create_synthesizer(self, voice_id: str, callback: ResultCallback):
        model, voice = self.get_voice_info(voice_id)
        from backendApp.core.logger import logger
        logger.info(f"Creating DashScope tts_v2 synthesizer with model {model}, voice {voice}")
        
        # Standardize on 22050Hz PCM using the AudioFormat object to avoid AttributeError
        return SpeechSynthesizer(
            model=model,
            voice=voice,
            format=AudioFormat.PCM_22050HZ_MONO_16BIT,
            callback=callback
        )

    async def stream_speech(self):
        """
        Helper to setup the audio queue and callback.
        """
        audio_queue = asyncio.Queue()
        callback = TTSStreamingCallback(audio_queue)
        return audio_queue, callback

    async def synthesize_stream(self, text: str, voice_id: str = None):
        """
        Non-streaming version for previews. Returns a generator of audio chunks.
        """
        from backendApp.core.logger import logger
        model, voice = self.get_voice_info(voice_id)
        logger.info(f"Synthesizing preview with tts_v2: model={model}, voice={voice}")
        
        audio_data = b""
        done_event = asyncio.Event()

        class PreviewCallback(ResultCallback):
            def on_open(self): pass
            def on_complete(self): 
                done_event.set()
            def on_error(self, message):
                logger.error(f"Preview TTS error: {message}")
                done_event.set()
            def on_data(self, data):
                nonlocal audio_data
                audio_data += data

        callback = PreviewCallback()
        synthesizer = SpeechSynthesizer(
            model=model, 
            voice=voice, 
            format=AudioFormat.MP3_22050HZ_MONO_256KBPS,
            callback=callback
        )
        
        # Run in thread since tts_v2 call is blocking
        def _call():
            synthesizer.call(text)
        
        await asyncio.to_thread(_call)
        await done_event.wait()
        
        # Yield in chunks for compatibility with existing StreamingResponse
        chunk_size = 4096
        for i in range(0, len(audio_data), chunk_size):
            yield audio_data[i:i+chunk_size]

