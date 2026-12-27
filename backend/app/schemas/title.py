from pydantic import BaseModel, ConfigDict
from typing import Optional


class TitleResponse(BaseModel):
    id: int
    name: str
    description: Optional[str] = None
    duration_seconds: int
    video_asset_url: Optional[str] = None
    genre: Optional[str] = None

    model_config = ConfigDict(from_attributes=True)