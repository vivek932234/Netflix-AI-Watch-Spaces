from pydantic import BaseModel, ConfigDict
from typing import Any


class TimelineEventResponse(BaseModel):
    id: int
    title_id: int
    ts_seconds: int
    event_type: str
    payload: dict[str, Any]

    model_config = ConfigDict(from_attributes=True)