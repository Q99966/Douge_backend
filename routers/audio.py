import os
import tempfile
from fastapi import APIRouter, Depends, UploadFile, File, Form, HTTPException, status
from fastapi.responses import StreamingResponse
from sqlalchemy.ext.asyncio import AsyncSession
from backendApp.core.database import get_db
from backendApp.core.auth import get_current_user
from backendApp.models.user import User
from backendApp.services.asr_service import ASRService
from backendApp.services.tts_service import TTSService
from backendApp.services.chat_history_service import ChatHistoryService
from backendApp.core.config import settings

from pydantic import BaseModel, Field, AliasChoices

from backendApp.core.logger import logger

router = APIRouter(prefix=f"{settings.API_V1_STR}/audio", tags=["audio"])
asr_service = ASRService()
tts_service = TTSService()

class TTSRequest(BaseModel):
    text: str = Field(default="你好，我是豆哥，这是我的语音预览")
    # 支持多种字段名以适配移动端 (voice_id 或 voiceId)
    voice_id: str = Field(..., validation_alias=AliasChoices('voice_id', 'voiceId'))

@router.post("/transcribe")
async def transcribe_audio(
    file: UploadFile = File(...),
    session_id: str = Form(...),
    current_user: User = Depends(get_current_user),
    db: AsyncSession = Depends(get_db)
):
    """
    接收音频文件进行识别，并将文本保存至用户历史记录中。
    """
    logger.info(f"Transcribing audio for user {current_user.id}, session {session_id}")
    if not file.filename.endswith(('.wav', '.pcm', '.mp3', '.m4a')):
         logger.warning(f"Unsupported file format: {file.filename}")
         raise HTTPException(status_code=400, detail="Unsupported file format")
         
    # Save to temp file
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name
        logger.debug(f"Temporary audio file saved at: {tmp_path}")
    except Exception as e:
        logger.exception("Failed to save temporary audio file")
        raise HTTPException(status_code=500, detail=f"Error saving file: {str(e)}")

    try:
        # Transcribe
        text = await asr_service.transcribe_audio(tmp_path)
        logger.info(f"Transcription result: {text[:50]}...")
    except Exception as e:
        logger.exception("ASR transcription failed")
        if os.path.exists(tmp_path):
            os.remove(tmp_path)
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    # Note: We NO LONGER save the message to chat history here.
    # The mobile app will receive this text and send it via the chat WebSocket/HTTP endpoint,
    # which is responsible for saving the message to ensure consistent processing (TTS, RAG, etc.).
        
    return {"text": text, "session_id": session_id}

@router.post("/synthesize")
async def synthesize_audio(
    request: TTSRequest,
    current_user: User = Depends(get_current_user)
):
    """
    生成指定音色的试听音频流 (MP3)。
    支持通过 JSON 请求体传入自定义 text 和 voice_id (及其别名 voiceId)。
    """
    logger.info(f"Synthesizing audio for user {current_user.id}, voice_id: {request.voice_id}")
    try:
        # Create the generator
        gen = tts_service.synthesize_stream(request.text, request.voice_id)
        
        # In our TTSService, the actual synthesis (SDK call) happens before the first yield.
        # To catch errors in the synthesis phase and return a proper 500 JSON response,
        # we need to start the generator and see if it raises.
        
        try:
            # peek at the first chunk to ensure synthesis started correctly
            # We wrap the generator to put back the first chunk
            async def wrapper():
                # This will trigger the code before the first 'yield' in synthesize_stream
                it = gen.__aiter__()
                try:
                    first_chunk = await it.__anext__()
                    yield first_chunk
                    async for chunk in it:
                        yield chunk
                except StopAsyncIteration:
                    # No chunks yielded
                    pass
                except Exception as e:
                    logger.exception(f"Exception during audio streaming: {e}")
                    # Note: once StreamingResponse starts, we can't change the status code.
                    # This catch is mainly for logging.
                    raise
            
            # Initiate the generator once here to catch immediate errors (like SDK failure)
            # because synthesize_stream awaits asyncio.to_thread before the first yield.
            # Fastapi's StreamingResponse doesn't await the generator until it starts sending headers.
            
            return StreamingResponse(wrapper(), media_type="audio/mpeg")

        except Exception as e:
             logger.exception(f"Synthesis failed before streaming: {e}")
             raise HTTPException(
                status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
                detail={"error": "TTS_SYNTHESIS_FAILED", "message": str(e)}
            )

    except HTTPException:
        raise
    except Exception as e:
        logger.exception(f"Unexpected error in synthesize_audio: {e}")
        raise HTTPException(
            status_code=status.HTTP_500_INTERNAL_SERVER_ERROR,
            detail={"error": "UNKNOWN_ERROR", "message": str(e)}
        )
