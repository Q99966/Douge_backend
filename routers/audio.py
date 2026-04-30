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

router = APIRouter(prefix=f"{settings.API_V1_STR}/audio", tags=["audio"])
asr_service = ASRService()
tts_service = TTSService()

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
    if not file.filename.endswith(('.wav', '.pcm', '.mp3', '.m4a')):
         raise HTTPException(status_code=400, detail="Unsupported file format")
         
    # Save to temp file
    try:
        with tempfile.NamedTemporaryFile(delete=False, suffix=os.path.splitext(file.filename)[1]) as tmp:
            content = await file.read()
            tmp.write(content)
            tmp_path = tmp.name
    except Exception as e:
        raise HTTPException(status_code=500, detail=f"Error saving file: {str(e)}")

    try:
        # Transcribe
        text = await asr_service.transcribe_audio(tmp_path)
    except Exception as e:
        os.remove(tmp_path)
        raise HTTPException(status_code=500, detail=str(e))
    finally:
        if os.path.exists(tmp_path):
            os.remove(tmp_path)

    if text:
        # Save to chat history
        await ChatHistoryService.save_message(db, current_user.id, session_id, "user", text)
        
    return {"text": text, "session_id": session_id}

@router.post("/synthesize")
async def synthesize_audio(
    voice_id: str = Form(...),
    current_user: User = Depends(get_current_user)
):
    """
    生成指定音色的试听音频流。
    """
    preview_text = "您好，我是您的专属语音助手，很高兴为您服务。"
    
    async def audio_generator():
        async for chunk in tts_service.synthesize_stream(preview_text, voice_id):
            yield chunk

    # PCM data needs headers or specific formats if we want to play it directly in some players,
    # but StreamingResponse with application/octet-stream is standard for PCM streams.
    # The client can handle PCM or we could encode it to WAV. For now, we stream PCM.
    return StreamingResponse(audio_generator(), media_type="application/octet-stream")
