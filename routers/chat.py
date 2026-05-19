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
from backendApp.services.rag_service import RAGService
from backendApp.schemas.chat import ChatRequest, ChatResponse, WSChatMessage, WSChatChunk, WSAudioChunk, SessionInfo, SessionMessage, WSToolStatus
from backendApp.core.auth import get_current_user
from backendApp.models.user import User
from datetime import datetime
from jose import jwt, JWTError
from backendApp.core.config import settings
from backendApp.core.logger import logger

router = APIRouter()
llm_service = LLMService()
tts_service = TTSService()
rag_service = RAGService()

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
        
        audio_sender_task = None
        synthesizer = None
        
        try:
            # 1. Fetch history and save user message
            history = []
            if session_id:
                history = await ChatHistoryService.get_history(db, user.id, session_id)
                await ChatHistoryService.save_message(db, user.id, session_id, "user", ws_message.content)
            
            # RAG Context Retrieval
            llm_input_text = ws_message.content
            if ws_message.use_rag:
                logger.info(f"RAG Mode enabled. Filter: {ws_message.course_filter}")
                chunks = await rag_service.retrieve_relevant_chunks(
                    db, 
                    ws_message.content, 
                    course_filter=ws_message.course_filter
                )
                if chunks:
                    logger.info(f"Retrieved {len(chunks)} relevant chunks.")
                    llm_input_text = rag_service.build_rag_prompt(ws_message.content, chunks)
                else:
                    logger.info("No relevant chunks found in knowledge base.")

            full_reply = ""
            
            # Streaming TTS setup
            if ws_message.use_tts:
                audio_queue, callback = await tts_service.stream_speech()
                # Deferred initialization: create synthesizer on first chunk
                synthesizer = None
                
                # Task to consume PCM chunks and send to WS
                async def send_audio_chunks():
                    chunk_count = 0
                    try:
                        # Signal start of audio stream
                        await websocket.send_text(json.dumps({"type": "audio_status", "status": "start"}))

                        while True:
                            pcm_data = await audio_queue.get()
                            if pcm_data is None: break
                            chunk_count += 1
                            encoded = base64.b64encode(pcm_data).decode("utf-8")
                            resp = {"type": "audio_chunk", "data": encoded, "format": "pcm"}
                            await websocket.send_text(json.dumps(resp))

                        # Signal end of audio stream
                        await websocket.send_text(json.dumps({"type": "audio_status", "status": "end"}))
                    except Exception as e:
                        logger.error(f"Error in audio_sender_task: {e}")
                    logger.info(f"Finished sending {chunk_count} PCM chunks")


                audio_sender_task = asyncio.create_task(send_audio_chunks())

            # 2. Stream LLM response
            logger.info("Starting LLM stream...")
            tts_buffer = ""
            async for event in llm_service.ask_stream(llm_input_text, history=history, use_tts=ws_message.use_tts):
                if event["type"] == "text":
                    chunk = event["content"]
                    full_reply += chunk
                    # Send text chunk to UI
                    resp = WSChatChunk(content=chunk, is_final=False)
                    await websocket.send_text(resp.model_dump_json())
                    
                    # Feed to TTS with small buffer to avoid connection flapping
                    if ws_message.use_tts:
                        if not synthesizer:
                            synthesizer = tts_service.create_synthesizer(user.voice_id, callback)
                        
                        tts_buffer += chunk
                        # Feed every 5 chars or on punctuation
                        if len(tts_buffer) >= 5 or any(p in chunk for p in ["。", "！", "？", ".", "!", "?", "\n"]):
                            try:
                                synthesizer.streaming_call(tts_buffer)
                                tts_buffer = ""
                            except Exception as e:
                                logger.error(f"Error feeding token to TTS: {e}")
                
                elif event["type"] == "tool":
                    # Send tool status to UI
                    status_msg = WSToolStatus(
                        status=event["status"],
                        tool_name=event.get("name")
                    )
                    await websocket.send_text(status_msg.model_dump_json())
            
            # Signal end of text to TTS
            if ws_message.use_tts:
                if tts_buffer:
                    try:
                        if not synthesizer:
                            synthesizer = tts_service.create_synthesizer(user.voice_id, callback)
                        synthesizer.streaming_call(tts_buffer)
                    except: pass
                
                if synthesizer:
                    try:
                        synthesizer.streaming_complete()
                    except Exception as e:
                        logger.error(f"Error signaling TTS complete: {e}")
                
                if audio_sender_task:
                    await audio_sender_task

            # 3. Save assistant reply
            if session_id:
                await ChatHistoryService.save_message(db, user.id, session_id, "assistant", full_reply)
            
            # Send final chunk
            final_resp = WSChatChunk(content="", is_final=True)
            await websocket.send_text(final_resp.model_dump_json())
            logger.info(f"Full reply sent and saved for session {session_id}")
            
        except asyncio.CancelledError:
            logger.warning(f"Processing task for session {session_id} was cancelled.")
            # Save partial reply if not empty
            if session_id and full_reply:
                try:
                    await ChatHistoryService.save_message(db, user.id, session_id, "assistant", full_reply + " [已打断]")
                except Exception as e:
                    logger.error(f"Failed to save partial reply: {e}")
            
            # Send a final chunk to signal end
            try:
                final_resp = WSChatChunk(content="", is_final=True)
                await websocket.send_text(final_resp.model_dump_json())
            except:
                pass
            if audio_sender_task and not audio_sender_task.done():
                audio_sender_task.cancel()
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
    
    # RAG Context Retrieval
    llm_input_text = request.message
    if request.use_rag:
        chunks = await rag_service.retrieve_relevant_chunks(
            db, 
            request.message, 
            course_filter=request.course_filter
        )
        if chunks:
            llm_input_text = rag_service.build_rag_prompt(request.message, chunks)

    # 1. Fetch history (User isolation)
    history = []
    if session_id:
        history = await ChatHistoryService.get_history(db, current_user.id, session_id)
        # 2. Save user message
        await ChatHistoryService.save_message(db, current_user.id, session_id, "user", request.message)
    
    full_reply = ""
    async for event in llm_service.ask_stream(llm_input_text, history=history):
        if event["type"] == "text":
            full_reply += event["content"]
    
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

@router.get(f"{settings.API_V1_STR}/rag/courses", response_model=List[str])
async def get_rag_courses(
    db: AsyncSession = Depends(get_db),
    current_user: User = Depends(get_current_user)
):
    """获取知识库中所有的课程列表"""
    from sqlalchemy import select, distinct
    from backendApp.models.document import DocumentChunk
    result = await db.execute(select(distinct(DocumentChunk.course_name)))
    return [row[0] for row in result.all() if row[0]]
