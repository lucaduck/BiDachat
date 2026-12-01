from datetime import date, datetime
from typing import Literal
from uuid import UUID

from pydantic import BaseModel, ConfigDict, Field, field_validator, model_validator

from app.models import User

UserRole = Literal["administrator", "technician"]
NAME = Field(min_length=1, max_length=120)


def _normalize_email(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = value.strip().lower()
    if "@" not in normalized:
        raise ValueError("Email address is invalid")
    return normalized


def _normalize_name(value: str | None) -> str | None:
    if value is None:
        return None
    normalized = " ".join(value.split())
    if not normalized:
        raise ValueError("Name is required")
    return normalized


class UserCreate(BaseModel):
    full_name: str = NAME
    email: str = Field(min_length=3, max_length=320)
    password: str = Field(min_length=1, max_length=1024)
    role: UserRole = "technician"
    registered_on: date | None = None
    access_ends_on: date | None = None

    _email = field_validator("email")(_normalize_email)
    _name = field_validator("full_name")(_normalize_name)


class UserUpdate(BaseModel):
    """Only the fields sent are changed; send access_ends_on: null to remove it."""

    full_name: str | None = Field(default=None, min_length=1, max_length=120)
    email: str | None = Field(default=None, min_length=3, max_length=320)
    password: str | None = Field(default=None, min_length=1, max_length=1024)
    is_active: bool | None = None
    role: UserRole | None = None
    registered_on: date | None = None
    access_ends_on: date | None = None

    _email = field_validator("email")(_normalize_email)
    _name = field_validator("full_name")(_normalize_name)

    @model_validator(mode="after")
    def reject_null_registration(self) -> "UserUpdate":
        if "registered_on" in self.model_fields_set and self.registered_on is None:
            raise ValueError("registered_on cannot be removed")
        return self


class UserResponse(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: UUID
    full_name: str
    email: str
    role: UserRole
    is_active: bool
    registered_on: date
    access_ends_on: date | None
    access_expired: bool
    created_by: UUID | None
    created_at: datetime
    updated_at: datetime

    @classmethod
    def from_user(cls, user: User, today: date) -> "UserResponse":
        return cls.model_validate(
            {
                **{
                    field: getattr(user, field)
                    for field in cls.model_fields
                    if field != "access_expired"
                },
                "access_expired": user.access_expired(today),
            }
        )
