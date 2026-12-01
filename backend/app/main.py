
from fastapi import FastAPI, Depends
from sqlalchemy import text
from sqlalchemy.orm import Session

from app.database.connection import get_db, engine, Base
from app.models.user import User
from app.routers.auth import router as auth_router

app = FastAPI(
    title="Netflix AI Watch Spaces",
    description="AI-powered interactive content and social watch spaces",
    version="1.0.0"
)

# Create database tables
Base.metadata.create_all(bind=engine)

# Register authentication routes
app.include_router(auth_router)


@app.get("/")
def home():
    return {
        "message": "Netflix AI Watch Spaces API is running"
    }


@app.get("/health/database")
def database_health(db: Session = Depends(get_db)):
    db.execute(text("SELECT 1"))

    return {
        "status": "healthy",
        "database": "connected"
    }
