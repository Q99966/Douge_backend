from pydantic import BaseModel, Field
from datetime import datetime
from typing import Optional, Literal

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
