from sqlalchemy.ext.asyncio import AsyncSession
from sqlalchemy import select, func, desc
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

    @staticmethod
    async def get_all_sessions(db: AsyncSession, user_id: int) -> List[Dict]:
        # 1. Get each session and its last update time
        stmt = select(
            ChatMessage.session_id,
            func.max(ChatMessage.created_at).label("updated_at")
        ).where(ChatMessage.user_id == user_id).group_by(ChatMessage.session_id).order_by(desc("updated_at"))
        
        result = await db.execute(stmt)
        session_rows = result.all()
        
        if not session_rows:
            return []

        # 2. To get the first message for each session efficiently:
        # Get the minimum ID for each session
        min_id_stmt = select(
            func.min(ChatMessage.id).label("min_id")
        ).where(ChatMessage.user_id == user_id).group_by(ChatMessage.session_id)
        
        min_ids_result = await db.execute(min_id_stmt)
        min_ids = [row[0] for row in min_ids_result.all()]

        # 3. Fetch the content for those minimum IDs
        content_stmt = select(ChatMessage.session_id, ChatMessage.content).where(ChatMessage.id.in_(min_ids))
        content_result = await db.execute(content_stmt)
        content_map = {row.session_id: row.content for row in content_result.all()}
        
        return [
            {
                "session_id": s.session_id, 
                "updated_at": s.updated_at, 
                "title": content_map.get(s.session_id, "")[:20] if content_map.get(s.session_id) else f"对话 {s.session_id[:8]}"
            } for s in session_rows
        ]

    @staticmethod
    async def get_messages_by_session_id(db: AsyncSession, user_id: int, session_id: str) -> List[Dict]:
        query = select(ChatMessage).where(
            ChatMessage.user_id == user_id,
            ChatMessage.session_id == session_id
        ).order_by(ChatMessage.created_at.asc())
        
        result = await db.execute(query)
        messages = result.scalars().all()
        
        return [
            {
                "text": m.content,
                "sender": "bot" if m.role == "assistant" else "user",
                "timestamp": m.created_at
            } for m in messages
        ]
