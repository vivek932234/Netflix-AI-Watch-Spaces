from pydantic import BaseModel, Field
from typing import Optional


class InteractionCreate(BaseModel):
    title_id: int = Field(gt=0)
    watched_seconds: int = Field(ge=0)
    completed: bool = False
    rating: Optional[int] = Field(default=None, ge=1, le=5)
    co_watch_user_ids: list[int] = Field(default_factory=list, max_length=49)
