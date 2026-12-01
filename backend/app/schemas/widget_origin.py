from datetime import datetime
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field


class WidgetOriginCreate(BaseModel):
    origin: str = Field(min_length=1, max_length=2048)
    note: str | None = Field(default=None, max_length=120)


class WidgetOriginResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    origin: str
    note: str | None
    created_by: UUID | None
    created_at: datetime
