from pydantic import BaseModel, Field, AliasChoices
from datetime import datetime
from typing import Optional, List, Literal

class ChatRequest(BaseModel):
    message: str
    session_id: Optional[str] = None
    use_rag: bool = False
    course_filter: Optional[str] = None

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
    use_tts: bool = Field(default=True, validation_alias=AliasChoices('use_tts', 'useTTS'))
    use_rag: bool = Field(default=False, validation_alias=AliasChoices('use_rag', 'useRAG'))
    course_filter: Optional[str] = Field(default=None, validation_alias=AliasChoices('course_filter', 'courseFilter'))
class WSChatChunk(BaseModel):
    type: Literal["chunk"] = "chunk"
    content: str
    is_final: bool = False

class WSToolStatus(BaseModel):
    type: Literal["tool_status"] = "tool_status"
    status: Literal["calling", "complete", "error"]
    tool_name: Optional[str] = None

class WSAudioChunk(BaseModel):
    type: Literal["audio_chunk"] = "audio_chunk"
    data: str # Base64 encoded audio data

class WSCtrlMessage(BaseModel):
    type: Literal["control"] = "control"
    command: str # e.g., "stop"

# Session Schemas
class SessionInfo(BaseModel):
    session_id: str
    title: str
    updated_at: datetime

class SessionMessage(BaseModel):
    text: str
    sender: str # 'user' or 'bot'
    timestamp: datetime
