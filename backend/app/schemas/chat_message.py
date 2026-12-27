
from pydantic import BaseModel, ConfigDict
from datetime import datetime


class ChatMessageResponse(BaseModel):
    id: int
    watch_space_id: int
    user_id: int
    username: str
    message: str
    created_at: datetime

    model_config = ConfigDict(from_attributes=True)
