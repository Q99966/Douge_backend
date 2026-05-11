import asyncio
from sqlalchemy import select
from backendApp.core.database import engine, Base, async_session
from backendApp.models.chat_history import ChatMessage
from backendApp.models.user import User
from backendApp.models.document import DocumentChunk
from backendApp.core.auth import get_password_hash

async def init_db():
    async with engine.begin() as conn:
        # Warning: This will delete existing data. 
        # In production, use migrations (like Alembic).
        # For development, we drop and recreate to apply schema changes.
        print("Enabling pgvector extension...")
        from sqlalchemy import text
        await conn.execute(text("CREATE EXTENSION IF NOT EXISTS vector"))
        
        print("Dropping and recreating all tables...")
        await conn.run_sync(Base.metadata.drop_all)
        await conn.run_sync(Base.metadata.create_all)
    print("Database tables created successfully.")

    # Create admin user if not exists
    async with async_session() as session:
        result = await session.execute(select(User).where(User.username == "admain"))
        admin = result.scalar_one_or_none()
        
        if not admin:
            admin = User(
                username="admain",
                password_hash=get_password_hash("chen123kk")
            )
            session.add(admin)
            await session.commit()
            print("Admin user 'admain' created successfully.")
        else:
            print("Admin user 'admain' already exists.")

if __name__ == "__main__":
    asyncio.run(init_db())
