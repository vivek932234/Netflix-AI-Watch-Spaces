
from pydantic import BaseModel, ConfigDict, Field
from typing import Optional


class WatchSpaceCreate(BaseModel):
    room_name: str = Field(..., min_length=3, max_length=255)
    title_id: Optional[int] = None
    max_participants: int = Field(default=25, ge=2, le=50)
    is_private: bool = True
    ai_verbosity: str = "normal"
    voting_enabled: bool = True


class WatchSpaceFromTMDBCreate(WatchSpaceCreate):
    tmdb_id: int = Field(..., gt=0)


class WatchSpaceResponse(BaseModel):
    id: int
    room_name: str
    invite_code: str
    title_id: Optional[int] = None
    trailer_url: Optional[str] = None
    video_asset_url: Optional[str] = None
    host_user_id: int
    status: str
    max_participants: int
    is_private: bool
    ai_verbosity: str
    voting_enabled: bool

    model_config = ConfigDict(from_attributes=True)


class WatchSpaceJoin(BaseModel):
    invite_code: str = Field(..., min_length=4, max_length=20)


class WatchSpaceJoinResponse(BaseModel):
    message: str
    watch_space_id: int
    room_name: str
