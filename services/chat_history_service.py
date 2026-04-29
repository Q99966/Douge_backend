from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select
from backendApp.models.chat_history import ChatMessage
from typing import List, Dict

class ChatHistoryService:
    @staticmethod
    async def get_history(db: AsyncSession, user_id: int, session_id: str, limit: int = 10) -> List[Dict[str, str]]:
        if not session_id:
            return []
        
        # Get last N messages for this session and user
        query = select(ChatMessage).where(
            ChatMessage.user_id == user_id,
            ChatMessage.session_id == session_id
        ).order_by(ChatMessage.created_at.asc()).limit(limit)
        
        result = await db.execute(query)
        messages = result.scalars().all()
        
        return [{"role": m.role, "content": m.content} for m in messages]

    @staticmethod
    async def save_message(db: AsyncSession, user_id: int, session_id: str, role: str, content: str):
        if not session_id:
            return
            
        new_msg = ChatMessage(
            user_id=user_id,
            session_id=session_id,
            role=role,
            content=content
        )
        db.add(new_msg)
        await db.commit()
