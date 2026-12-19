
import uuid

from datetime import datetime

from sqlalchemy import (
    Integer,
    DateTime,
    String,
    func,
    CheckConstraint,
)
from sqlalchemy.dialects.postgresql import UUID
from sqlalchemy.orm import Mapped, mapped_column

from app.db.base import Base

class RegistrationToken(Base):
    __tablename__ = "registration_tokens"

    __table_args__ = (
        CheckConstraint(
            "failed_attempts >= 0",
            name="ck_registration_token_failed_attempts"
        ),
    )

    id: Mapped[uuid.UUID] = mapped_column(UUID(as_uuid=True),primary_key=True,default=uuid.uuid4)

    jti: Mapped[str] = mapped_column(String(64), unique=True,nullable=False,index=True)

    failed_attempts: Mapped[int] = mapped_column(Integer,default=0,server_default="0",nullable=False)

    consumed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True),nullable=True)

    expires_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),nullable=False,index=True)

    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True),server_default=func.now(),nullable=False)
