from pydantic import BaseModel, Field, AliasChoices
from datetime import datetime
from typing import Optional, List, Literal

class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None

class ChatResponse(BaseModel):
    reply: str
    timestamp: datetime = Field(default_factory=datetime.utcnow)

# Audio Schemas
class SynthesizeRequest(BaseModel):
    voice_id: str = Field(validation_alias=AliasChoices('voice_id', 'voiceId'))

# WebSocket Message Schemas
class WSChatMessage(BaseModel):
    type: Literal["message"] = "message"
    content: str
    session_id: Optional[str] = None
    use_tts: bool = True

class WSChatChunk(BaseModel):
    type: Literal["chunk"] = "chunk"
    content: str
    is_final: bool = False

class WSAudioChunk(BaseModel):
    type: Literal["audio_chunk"] = "audio_chunk"
    data: str # Base64 encoded audio data

# Session Schemas
class SessionInfo(BaseModel):
    session_id: str
    title: str
    updated_at: datetime

class SessionMessage(BaseModel):
    text: str
    sender: str # 'user' or 'bot'
    timestamp: datetime
