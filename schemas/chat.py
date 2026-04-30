from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, List, Literal

class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None

class ChatResponse(BaseModel):
    reply: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)

# WebSocket Message Schemas
class WSChatMessage(BaseModel):
    type: Literal["message"] = "message"
    content: str
    session_id: Optional[str] = None

class WSChatChunk(BaseModel):
    type: Literal["chunk"] = "chunk"
    content: str
    is_final: bool = False

# Session Schemas
class SessionInfo(BaseModel):
    session_id: str
    title: str
    updated_at: datetime

class SessionMessage(BaseModel):
    text: str
    sender: str # 'user' or 'bot'
    timestamp: datetime
