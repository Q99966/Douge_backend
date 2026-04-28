from fastapi import FastAPI
from backendApp.routers import chat
from backendApp.core.config import settings

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION
)

# Include routers without global prefix to match mobile requirements specifically
app.include_router(chat.router, tags=["chat"])

@app.get("/")
async def root():
    return {"message": f"Welcome to {settings.PROJECT_NAME} API"}

if __name__ == "__main__":
    import uvicorn
    uvicorn.run("backendApp.main:app", host="0.0.0.0", port=8000, reload=True)
