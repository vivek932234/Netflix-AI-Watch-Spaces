
from fastapi import FastAPI, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session
from fastapi.middleware.cors import CORSMiddleware
from app.routers.watch_spaces import router as watch_spaces_router
from app.database.connection import get_db
from app.routers.auth import router as auth_router
from app.routers.titles import router as titles_router
from app.routers.websocket import router as websocket_router
from app.routers.chat import router as chat_router
from app.routers.timeline import router as timeline_router
from app.routers import tmdb
from app.routers.ai_qa import router as ai_qa_router
from app.routers.recommendations import router as recommendations_router
from app.routers.variations import router as variations_router
import os


app = FastAPI(
    title="Netflix AI Watch Spaces",
    description="AI-powered interactive content and social watch spaces",
    version="1.0.0"
)

app.add_middleware(
    CORSMiddleware,
    allow_origins=[
    "http://localhost:5173",
    "http://127.0.0.1:5173",
os.getenv("FRONTEND_URL", "http://localhost:5173"),],
    allow_credentials=True,
    allow_methods=["*"],
    allow_headers=["*"],
)

# Register authentication routes
app.include_router(auth_router)
app.include_router(watch_spaces_router)
app.include_router(titles_router)
app.include_router(websocket_router)
app.include_router(chat_router)
app.include_router(timeline_router)
app.include_router(tmdb.router)
app.include_router(ai_qa_router)
app.include_router(recommendations_router)
app.include_router(variations_router)

@app.get("/")
def home():
    return {
        "message": "Netflix AI Watch Spaces API is running"
    }


@app.get("/health")
def health():
    return {"status": "healthy"}


@app.get("/health/database")
def database_health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))

    return {
        "status": "healthy",
        "database": "connected"
    }
