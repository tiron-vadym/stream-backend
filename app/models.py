from datetime import datetime

from sqlalchemy import (
    DateTime,
    Enum as SqlEnum,
    ForeignKey,
    Integer,
    String,
    Text,
    UniqueConstraint,
    func,
)
from sqlalchemy.orm import Mapped, mapped_column, relationship

from app.database import Base
from app.enums import ExpeditionStatus, MemberState, UserRole


class User(Base):
    __tablename__ = "users"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    email: Mapped[str] = mapped_column(String(255), unique=True, nullable=False, index=True)
    name: Mapped[str] = mapped_column(String(255), nullable=False)
    password_hash: Mapped[str] = mapped_column(String(255), nullable=False)
    role: Mapped[UserRole] = mapped_column(SqlEnum(UserRole), nullable=False)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    expeditions_as_chief: Mapped[list["Expedition"]] = relationship(back_populates="chief")
    memberships: Mapped[list["ExpeditionMember"]] = relationship(back_populates="user")


class Expedition(Base):
    __tablename__ = "expeditions"

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    title: Mapped[str] = mapped_column(String(255), nullable=False)
    description: Mapped[str | None] = mapped_column(Text, nullable=True)
    status: Mapped[ExpeditionStatus] = mapped_column(
        SqlEnum(ExpeditionStatus), nullable=False, default=ExpeditionStatus.draft
    )
    start_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), nullable=False)
    end_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)
    capacity: Mapped[int] = mapped_column(Integer, nullable=False)
    chief_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    created_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    updated_at: Mapped[datetime] = mapped_column(
        DateTime(timezone=True), server_default=func.now(), onupdate=func.now(), nullable=False
    )

    chief: Mapped[User] = relationship(back_populates="expeditions_as_chief")
    members: Mapped[list["ExpeditionMember"]] = relationship(back_populates="expedition")


class ExpeditionMember(Base):
    __tablename__ = "expedition_members"
    __table_args__ = (UniqueConstraint("expedition_id", "user_id", name="uq_expedition_member"),)

    id: Mapped[int] = mapped_column(Integer, primary_key=True, index=True)
    expedition_id: Mapped[int] = mapped_column(ForeignKey("expeditions.id"), nullable=False, index=True)
    user_id: Mapped[int] = mapped_column(ForeignKey("users.id"), nullable=False, index=True)
    state: Mapped[MemberState] = mapped_column(SqlEnum(MemberState), nullable=False, default=MemberState.invited)
    invited_at: Mapped[datetime] = mapped_column(DateTime(timezone=True), server_default=func.now(), nullable=False)
    confirmed_at: Mapped[datetime | None] = mapped_column(DateTime(timezone=True), nullable=True)

    expedition: Mapped[Expedition] = relationship(back_populates="members")
    user: Mapped[User] = relationship(back_populates="memberships")
