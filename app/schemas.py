from datetime import datetime

from pydantic import BaseModel, ConfigDict, EmailStr, Field

from app.enums import ExpeditionStatus, MemberState, UserRole


class TokenResponse(BaseModel):
    access_token: str
    token_type: str = "bearer"


class UserCreate(BaseModel):
    email: EmailStr
    name: str = Field(min_length=1, max_length=255)
    password: str = Field(min_length=6, max_length=128)
    role: UserRole


class UserRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    email: EmailStr
    name: str
    role: UserRole
    created_at: datetime
    updated_at: datetime


class ExpeditionCreate(BaseModel):
    title: str = Field(min_length=1, max_length=255)
    description: str | None = None
    start_at: datetime
    capacity: int = Field(ge=1)


class ExpeditionRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    title: str
    description: str | None
    status: ExpeditionStatus
    start_at: datetime
    end_at: datetime | None
    capacity: int
    chief_id: int
    created_at: datetime
    updated_at: datetime


class InviteMemberPayload(BaseModel):
    user_id: int


class ExpeditionMemberRead(BaseModel):
    model_config = ConfigDict(from_attributes=True)

    id: int
    expedition_id: int
    user_id: int
    state: MemberState
    invited_at: datetime
    confirmed_at: datetime | None


class StatusUpdatePayload(BaseModel):
    status: ExpeditionStatus
