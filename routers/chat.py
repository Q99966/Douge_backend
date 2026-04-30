import json
import base64
import asyncio
from typing import List
from fastapi import APIRouter, WebSocket, WebSocketDisconnect, Depends, HTTPException, status
from sqlalchemy.ext.asyncio import AsyncSession
from backendApp.core.database import get_db, async_session
from backendApp.services.llm_service import LLMService
from backendApp.services.tts_service import TTSService
from backendApp.services.chat_history_service import ChatHistoryService
from backendApp.schemas.chat import ChatRequest, ChatResponse, WSChatMessage, WSChatChunk, WSAudioChunk, SessionInfo, SessionMessage
from backendApp.core.auth import get_current_user
from backendApp.models.user import User
from datetime import datetime
from jose import jwt, JWTError
from backendApp.core.config import settings

router = APIRouter()
llm_service = LLMService()
tts_service = TTSService()

async def get_token_from_ws(websocket: WebSocket):
    token = websocket.query_params.get("token")
    if not token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return None
    return token

@router.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket, db: AsyncSession = Depends(get_db)):
    token = await get_token_from_ws(websocket)
    if not token:
        return

    try:
        payload = jwt.decode(token, settings.JWT_SECRET_KEY, algorithms=[settings.ALGORITHM])
        username: str = payload.get("sub")
        if not username:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        
        # Get user
        from sqlalchemy import select
        result = await db.execute(select(User).where(User.username == username))
        user = result.scalar_one_or_none()
        if not user:
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return

    except (JWTError, Exception):
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_text()
            message_data = json.loads(data)
            
            # Validate using schema
            ws_message = WSChatMessage(**message_data)
            
            if ws_message.content:
                session_id = ws_message.session_id
                
                # 1. Fetch history (User isolation)
                history = []
                if session_id:
                    history = await ChatHistoryService.get_history(db, user.id, session_id)
                    # 2. Save user message
                    await ChatHistoryService.save_message(db, user.id, session_id, "user", ws_message.content)
                
                full_reply = ""
                
                async def process_tts(text_chunk):
                    async for audio_bytes in tts_service.synthesize_stream(text_chunk, user.voice_id):
                        if audio_bytes:
                            encoded_audio = base64.b64encode(audio_bytes).decode("utf-8")
                            audio_resp = WSAudioChunk(data=encoded_audio)
                            try:
                                await websocket.send_text(audio_resp.model_dump_json())
                            except Exception:
                                break

                # Stream LLM response
                tts_tasks = []
                async for chunk in llm_service.ask_stream(ws_message.content, history=history):
                    full_reply += chunk
                    resp = WSChatChunk(content=chunk, is_final=False)
                    await websocket.send_text(resp.model_dump_json())
                    
                    # Trigger TTS for this chunk concurrently
                    if chunk.strip():
                        tts_tasks.append(asyncio.create_task(process_tts(chunk)))
                
                # Wait for all TTS tasks to finish before sending final chunk
                if tts_tasks:
                    await asyncio.gather(*tts_tasks)

                # 3. Save assistant reply
                if session_id:
                    await ChatHistoryService.save_message(db, user.id, session_id, "assistant", full_reply)
                
                # Send final chunk
                final_resp = WSChatChunk(content="", is_final=True)
                await websocket.send_text(final_resp.model_dump_json())
                
    except WebSocketDisconnect:
        pass
    except Exception as e:
        print(f"WebSocket Error: {e}")
        try:
            await websocket.close()
        except:
            pass

@router.post("/api/chat", response_model=ChatResponse)
async def http_chat(
    request: ChatRequest, 
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    session_id = request.session_id
    
    # 1. Fetch history (User isolation)
    history = []
    if session_id:
        history = await ChatHistoryService.get_history(db, current_user.id, session_id)
        # 2. Save user message
        await ChatHistoryService.save_message(db, current_user.id, session_id, "user", request.message)
    
    full_reply = ""
    async for chunk in llm_service.ask_stream(request.message, history=history):
        full_reply += chunk
    
    # 3. Save assistant reply
    if session_id:
        await ChatHistoryService.save_message(db, current_user.id, session_id, "assistant", full_reply)
    
    return ChatResponse(
        reply=full_reply,
        timestamp=datetime.utcnow()
    )

@router.get(f"{settings.API_V1_STR}/sessions", response_model=List[SessionInfo])
async def get_sessions(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取当前用户的所有会话列表"""
    return await ChatHistoryService.get_all_sessions(db, current_user.id)

@router.get(f"{settings.API_V1_STR}/sessions/{{session_id}}/messages", response_model=List[SessionMessage])
async def get_session_messages(
    session_id: str,
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取指定会话的历史消息"""
    return await ChatHistoryService.get_messages_by_session_id(db, current_user.id, session_id)
