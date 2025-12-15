import datetime as dt
from typing import Optional
from pydantic import BaseModel, Field

class ChatCreateIn(BaseModel):
    title: str | None = None

class ChatOut(BaseModel):
    id: str
    title: str

class MessageOut(BaseModel):
    id: str
    role: str
    content: str
    created_at: dt.datetime
    collection_name: Optional[str] = None
    meta: Optional[dict] = None
    think: Optional[str] = Field(default=None)

    model_config = dict(from_attributes=True)

class ChatListItem(BaseModel):
    id: str
    title: str
    created_at: dt.datetime
    updated_at: dt.datetime
    last_message: Optional[str] = None
    last_message_at: Optional[dt.datetime] = None

