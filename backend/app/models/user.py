from datetime import datetime
from uuid import UUID, uuid4

from sqlalchemy import Boolean, DateTime, ForeignKey, Index, Text, func
from sqlalchemy.dialects.postgresql import UUID as PostgreSQLUUID
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database.base import Base

ADMINISTRATOR = "administrator"
TECHNICIAN = "technician"


class User(Base):
    __tablename__ = "users"
    __table_args__ = (Index("users_created_by_idx", "created_by"),)

    id: Mapped[UUID] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        primary_key=True,
        default=uuid4,
    )
    email: Mapped[str] = mapped_column(Text, nullable=False)
    password_hash: Mapped[str] = mapped_column(Text, nullable=False)
    # Administrators manage accounts; technicians do everything else (RF-40).
    role: Mapped[str] = mapped_column(Text, nullable=False, server_default=TECHNICIAN)
    created_by: Mapped[UUID | None] = mapped_column(
        PostgreSQLUUID(as_uuid=True),
        ForeignKey("users.id", ondelete="SET NULL"),
    )
    is_active: Mapped[bool] = mapped_column(
        Boolean,
        nullable=False,
        server_default="true",
    )
    created_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
        onupdate=func.now(),
    )
    creator: Mapped["User | None"] = relationship(
        remote_side="User.id",
        foreign_keys=[created_by],
        back_populates="created_users",
    )
    created_users: Mapped[list["User"]] = relationship(
        foreign_keys=[created_by],
        back_populates="creator",
    )
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True),
        nullable=False,
        server_default=func.now(),
    )
