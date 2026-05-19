from fastapi import FastAPI
from backendApp.routers import chat, auth, audio
from backendApp.core.config import settings

app = FastAPI(
    title=settings.PROJECT_NAME,
    version=settings.VERSION
)

# Include routers
app.include_router(auth.router, prefix=settings.API_V1_STR)
app.include_router(audio.router)
app.include_router(chat.router) # Chat routes are usually top-level or custom prefixed in this project

@app.get("/")
async def root():
    return {"message": f"Welcome to {settings.PROJECT_NAME} API"}

if __name__ == "__main__":
    import uvicorn
    
    # Back to single-worker for Windows compatibility (Fixes WinError 10022)
    # FastAPI handles concurrency via async/await even in a single worker.
    uvicorn.run(
        "backendApp.main:app", 
        host="0.0.0.0", 
        port=18081, 
        reload=True
    )
