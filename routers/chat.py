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
from backendApp.core.logger import logger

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
            logger.warning("WebSocket connection failed: No username in payload")
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return
        
        from sqlalchemy import select
        result = await db.execute(select(User).where(User.username == username))
        user = result.scalar_one_or_none()
        if not user:
            logger.warning(f"WebSocket connection failed: User {username} not found")
            await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
            return

    except (JWTError, Exception) as e:
        logger.error(f"WebSocket authentication error: {e}")
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await websocket.accept()
    logger.info(f"WebSocket accepted for user: {username}")
    
    # Track the current background processing task to allow cancellation
    current_task: asyncio.Task = None

    async def process_chat_message(ws_message: WSChatMessage):
        session_id = ws_message.session_id
        logger.info(f"Processing message (TTS: {ws_message.use_tts}) for session {session_id}: {ws_message.content[:50]}...")
        
        try:
            # 1. Fetch history and save user message
            history = []
            if session_id:
                # Need a new session for background task if db is not thread safe, 
                # but FastAPI Depends(get_db) gives us a session. 
                # Note: We are in the same async loop, so it's fine.
                history = await ChatHistoryService.get_history(db, user.id, session_id)
                await ChatHistoryService.save_message(db, user.id, session_id, "user", ws_message.content)
            
            full_reply = ""
            tts_tasks = []
            sentence_buffer = ""
            punctuations = {"。", "！", "？", ".", "!", "?", "\n"}

            async def process_tts(text_chunk):
                try:
                    async for audio_bytes in tts_service.synthesize_stream(text_chunk, user.voice_id):
                        if audio_bytes:
                            encoded_audio = base64.b64encode(audio_bytes).decode("utf-8")
                            audio_resp = WSAudioChunk(data=encoded_audio)
                            await websocket.send_text(audio_resp.model_dump_json())
                except asyncio.CancelledError:
                    logger.info(f"TTS synthesis cancelled for text: {text_chunk[:10]}...")
                    raise
                except Exception as e:
                    logger.error(f"Error in background TTS synthesis: {e}")

            # Stream LLM response
            logger.info("Starting LLM stream...")
            async for chunk in llm_service.ask_stream(ws_message.content, history=history):
                full_reply += chunk
                # Send text chunk
                resp = WSChatChunk(content=chunk, is_final=False)
                await websocket.send_text(resp.model_dump_json())
                
                if ws_message.use_tts:
                    sentence_buffer += chunk
                    if any(p in chunk for p in punctuations) or len(sentence_buffer) > 30:
                        if sentence_buffer.strip():
                            text_to_synthesize = sentence_buffer
                            sentence_buffer = ""
                            tts_tasks.append(asyncio.create_task(process_tts(text_to_synthesize)))
            
            if ws_message.use_tts and sentence_buffer.strip():
                tts_tasks.append(asyncio.create_task(process_tts(sentence_buffer)))
            
            if tts_tasks:
                await asyncio.gather(*tts_tasks)

            # Save assistant reply
            if session_id:
                await ChatHistoryService.save_message(db, user.id, session_id, "assistant", full_reply)
            
            # Send final chunk
            final_resp = WSChatChunk(content="", is_final=True)
            await websocket.send_text(final_resp.model_dump_json())
            logger.info(f"Full reply sent and saved for session {session_id}")
            
        except asyncio.CancelledError:
            logger.warning(f"Processing task for session {session_id} was cancelled.")
            # Clean up pending TTS tasks
            for t in tts_tasks:
                if not t.done():
                    t.cancel()
            # Send a final chunk to signal end even if cancelled
            try:
                final_resp = WSChatChunk(content="", is_final=True)
                await websocket.send_text(final_resp.model_dump_json())
            except:
                pass
            raise
        except Exception as e:
            logger.error(f"Error processing WS message: {e}")
            try:
                await websocket.send_text(json.dumps({"type": "error", "message": str(e)}))
            except:
                pass

    try:
        while True:
            data = await websocket.receive_text()
            message_data = json.loads(data)
            msg_type = message_data.get("type")
            
            if msg_type == "message":
                # Cancel existing task if any
                if current_task and not current_task.done():
                    current_task.cancel()
                    logger.info("Cancelled previous processing task to start new one.")
                
                ws_message = WSChatMessage(**message_data)
                current_task = asyncio.create_task(process_chat_message(ws_message))
                
            elif msg_type == "control":
                from backendApp.schemas.chat import WSCtrlMessage
                ctrl_msg = WSCtrlMessage(**message_data)
                if ctrl_msg.command == "stop":
                    if current_task and not current_task.done():
                        current_task.cancel()
                        logger.info("Stop command received: Cancelled current processing task.")
                    else:
                        logger.info("Stop command received but no task was running.")
            
    except WebSocketDisconnect:
        logger.info("WebSocket disconnected")
        if current_task and not current_task.done():
            current_task.cancel()
    except Exception as e:
        logger.error(f"WebSocket Loop Error: {e}")
        if current_task and not current_task.done():
            current_task.cancel()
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
