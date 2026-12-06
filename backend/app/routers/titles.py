
from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session

from app.database.connection import get_db
from app.models.title import Title
from app.schemas.title import TitleResponse

router = APIRouter(prefix="/titles", tags=["Movies"])

@router.get("/", response_model=list[TitleResponse])
def get_all_titles(db: Session = Depends(get_db)):
    titles = db.query(Title).all()
    return titles