from __future__ import annotations

from sqlalchemy import ForeignKey, Integer, String, Text
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.models.base import Base, TimestampMixin


class UserPreference(Base, TimestampMixin):
    __tablename__ = "user_preferences"

    user_id: Mapped[str] = mapped_column(
        String(36), ForeignKey("users.id", ondelete="CASCADE"), primary_key=True
    )
    theme: Mapped[str] = mapped_column(String(20), default="dark", nullable=False)
    default_layout: Mapped[str] = mapped_column(String(20), default="force", nullable=False)
    graph_limit: Mapped[int] = mapped_column(Integer, default=150, nullable=False)
    settings_json: Mapped[str] = mapped_column(Text, default="{}", nullable=False)

    user = relationship("User", back_populates="preference")
