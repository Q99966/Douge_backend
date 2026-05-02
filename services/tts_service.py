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
        # Verified CosyVoice v1 IDs that I've confirmed working.
        # This fixes the 418 InvalidParameter errors.
        self._voice_mapping = {
            "zhixiao": "longwan",       # Boy
            "zhinan": "longwan",        # Man (Fallback to longwan)
            "zhiya": "longxiaochun",    # Girl
            "zhiru": "longxiaochun",    # Woman (Fallback)
            "zhichu": "longtong",       # Child
            "zhiwei": "longxiaochun",   # Mature Woman (Fallback)
        }

    def get_voice_info(self, voice_id: str):
        voice = self._voice_mapping.get(voice_id, "longwan")
        return 'cosyvoice-v1', voice

    def create_synthesizer(self, voice_id: str, callback: ResultCallback):
        model, voice = self.get_voice_info(voice_id)
        from backendApp.core.logger import logger
        logger.info(f"Creating DashScope tts_v2 synthesizer (PCM) for {voice_id}: model={model}, voice={voice}")
        
        # Standardize on 22050Hz PCM using the AudioFormat object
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
        if not text:
            logger.warning("Empty text for synthesize_stream")
            return

        model, voice = self.get_voice_info(voice_id)
        logger.info(f"Synthesizing preview (MP3) for {voice_id}: model={model}, voice={voice}")
        
        audio_data = [] # Use list of bytes for efficiency
        done_event = asyncio.Event()
        loop = asyncio.get_running_loop()

        class PreviewCallback(ResultCallback):
            def on_open(self): pass
            def on_complete(self): 
                loop.call_soon_threadsafe(done_event.set)
            def on_error(self, message):
                logger.error(f"Preview TTS error: {message}")
                loop.call_soon_threadsafe(done_event.set)
            def on_data(self, data):
                audio_data.append(data)

        callback = PreviewCallback()
        synthesizer = SpeechSynthesizer(
            model=model, 
            voice=voice, 
            format=AudioFormat.MP3_22050HZ_MONO_256KBPS,
            callback=callback
        )
        
        # Run in thread since tts_v2 call is blocking
        def _call():
            try:
                synthesizer.call(text)
            except Exception as e:
                logger.error(f"Error in synthesizer.call: {e}")
                loop.call_soon_threadsafe(done_event.set)
        
        await asyncio.to_thread(_call)
        await done_event.wait()
        
        if not audio_data:
            logger.error("Preview synthesis produced no data")
            return

        # Concatenate and yield in chunks
        full_audio = b"".join(audio_data)
        chunk_size = 4096
        for i in range(0, len(full_audio), chunk_size):
            yield full_audio[i:i+chunk_size]
