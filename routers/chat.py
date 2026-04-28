import json
from fastapi import APIRouter, WebSocket, WebSocketDisconnect
from backendApp.services.llm_service import LLMService
from backendApp.schemas.chat import ChatRequest, ChatResponse, WSChatMessage, WSChatChunk
from datetime import datetime

router = APIRouter()
llm_service = LLMService()

@router.websocket("/ws/chat")
async def websocket_chat(websocket: WebSocket):
    await websocket.accept()
    try:
        while True:
            data = await websocket.receive_text()
            message_data = json.loads(data)
            
            # Validate using schema
            ws_message = WSChatMessage(**message_data)
            
            if ws_message.content:
                async for chunk in llm_service.ask_stream(ws_message.content):
                    resp = WSChatChunk(content=chunk, is_final=False)
                    await websocket.send_text(resp.model_dump_json())
                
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
async def http_chat(request: ChatRequest):
    full_reply = ""
    async for chunk in llm_service.ask_stream(request.message):
        full_reply += chunk
    
    return ChatResponse(
        reply=full_reply,
        timestamp=datetime.utcnow()
    )
