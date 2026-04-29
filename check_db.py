import asyncio
from backendApp.core.database import engine
from sqlalchemy import text

async def check():
    async with engine.connect() as conn:
        result = await conn.execute(text("SELECT column_name FROM information_schema.columns WHERE table_name = 'chat_messages'"))
        columns = [row[0] for row in result]
        print(f"Columns in chat_messages: {columns}")
        
        result = await conn.execute(text("SELECT table_name FROM information_schema.tables WHERE table_schema = 'public'"))
        tables = [row[0] for row in result]
        print(f"Tables in database: {tables}")

if __name__ == "__main__":
    asyncio.run(check())
