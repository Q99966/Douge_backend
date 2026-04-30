from pydantic import BaseModel
from datetime import datetime
from typing import Optional

class UserBase(BaseModel):
    username: str

    model_config = {
        "from_attributes": True
    }

class UserCreate(UserBase):
    password: str

class UserUpdate(BaseModel):
    voice_id: str

class UserLogin(UserBase):
    password: str

class UserResponse(UserBase):
    id: int
    voice_id: str
    created_at: datetime

class Token(BaseModel):
    access_token: str
    token_type: str
    username: str

class TokenData(BaseModel):
    username: Optional[str] = None
