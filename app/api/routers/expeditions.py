from fastapi import APIRouter, Depends
from sqlalchemy.orm import Session
from starlette import status

from app.api.dependencies import get_current_user
from app.database import get_db
from app.models import Expedition, ExpeditionMember, User
from app.schemas import (
    ExpeditionCreate,
    ExpeditionMemberRead,
    ExpeditionRead,
    InviteMemberPayload,
    StatusUpdatePayload,
)
from app.services.expedition_service import (
    change_expedition_status,
    confirm_member_invitation,
    create_expedition,
    ensure_expedition_access,
    invite_member_to_expedition,
    list_user_expeditions,
)

router = APIRouter(prefix="/expeditions", tags=["expeditions"])


@router.post("", response_model=ExpeditionRead, status_code=status.HTTP_201_CREATED)
def create_expedition_endpoint(
    payload: ExpeditionCreate,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Expedition:
    return create_expedition(db, current_user, payload)


@router.get("", response_model=list[ExpeditionRead])
def list_my_expeditions(
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> list[Expedition]:
    return list_user_expeditions(db, current_user.id)


@router.get("/{expedition_id}", response_model=ExpeditionRead)
def get_expedition(
    expedition_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Expedition:
    return ensure_expedition_access(db, expedition_id, current_user.id)


@router.post(
    "/{expedition_id}/invite",
    response_model=ExpeditionMemberRead,
    status_code=status.HTTP_201_CREATED,
)
async def invite_member(
    expedition_id: int,
    payload: InviteMemberPayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExpeditionMember:
    return await invite_member_to_expedition(db, expedition_id, payload, current_user)


@router.post("/{expedition_id}/confirm", response_model=ExpeditionMemberRead)
async def confirm_invitation(
    expedition_id: int,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> ExpeditionMember:
    return await confirm_member_invitation(db, expedition_id, current_user)


@router.post("/{expedition_id}/status", response_model=ExpeditionRead)
async def update_expedition_status(
    expedition_id: int,
    payload: StatusUpdatePayload,
    db: Session = Depends(get_db),
    current_user: User = Depends(get_current_user),
) -> Expedition:
    return await change_expedition_status(db, expedition_id, payload, current_user)
