from datetime import datetime, timezone
from typing import cast

from fastapi import HTTPException
from sqlalchemy import func, or_, select
from sqlalchemy.orm import Session
from starlette import status

from app.enums import ExpeditionStatus, MemberState, UserRole
from app.models import Expedition, ExpeditionMember, User
from app.schemas import ExpeditionCreate, InviteMemberPayload, StatusUpdatePayload
from app.services.event_service import emit_expedition_event


def utc_now() -> datetime:
    return datetime.now(timezone.utc)


def normalize_datetime(value: datetime) -> datetime:
    if value.tzinfo is None:
        return value.replace(tzinfo=timezone.utc)
    return value


def get_expedition_or_404(db: Session, expedition_id: int) -> Expedition:
    expedition = db.get(Expedition, expedition_id)
    if expedition is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="Expedition not found")
    return cast(Expedition, cast(object, expedition))


def ensure_expedition_access(db: Session, expedition_id: int, user_id: int) -> Expedition:
    expedition = get_expedition_or_404(db, expedition_id)
    membership = db.scalar(
        select(ExpeditionMember).where(
            ExpeditionMember.expedition_id == expedition_id,
            ExpeditionMember.user_id == user_id,
        )
    )
    if expedition.chief_id != user_id and membership is None:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="No access to this expedition")
    return expedition


def list_user_expeditions(db: Session, user_id: int) -> list[Expedition]:
    query = (
        select(Expedition)
        .outerjoin(ExpeditionMember, Expedition.id == ExpeditionMember.expedition_id)
        .where(
            or_(
                Expedition.chief_id == user_id,
                ExpeditionMember.user_id == user_id,
            )
        )
        .distinct()
        .order_by(Expedition.id)
    )
    return list(db.scalars(query).all())


def validate_transition(current: ExpeditionStatus, target: ExpeditionStatus) -> None:
    allowed = {
        ExpeditionStatus.draft: {ExpeditionStatus.ready},
        ExpeditionStatus.ready: {ExpeditionStatus.active},
        ExpeditionStatus.active: {ExpeditionStatus.finished},
        ExpeditionStatus.finished: set(),
    }
    if target not in allowed[current]:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail=f"Invalid transition: {current.value} -> {target.value}",
        )


def validate_ready_to_active(db: Session, expedition: Expedition) -> None:
    if normalize_datetime(expedition.start_at) > utc_now():
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="Cannot start before start_at")

    confirmed_member_ids = db.scalars(
        select(ExpeditionMember.user_id).where(
            ExpeditionMember.expedition_id == expedition.id,
            ExpeditionMember.state == MemberState.confirmed,
        )
    ).all()
    confirmed_count = len(confirmed_member_ids)

    if confirmed_count < 2:
        raise HTTPException(status_code=status.HTTP_400_BAD_REQUEST, detail="At least 2 confirmed members required")
    if confirmed_count > expedition.capacity:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Confirmed members exceed expedition capacity",
        )

    conflict_count = db.scalar(
        select(func.count(ExpeditionMember.id))
        .join(Expedition, Expedition.id == ExpeditionMember.expedition_id)
        .where(
            ExpeditionMember.user_id.in_(confirmed_member_ids),
            ExpeditionMember.state == MemberState.confirmed,
            Expedition.status == ExpeditionStatus.active,
            Expedition.id != expedition.id,
        )
    )
    if conflict_count and conflict_count > 0:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Some confirmed members are already in another active expedition",
        )


def create_expedition(db: Session, chief: User, payload: ExpeditionCreate) -> Expedition:
    if chief.role != UserRole.chief:
        raise HTTPException(status_code=status.HTTP_403_FORBIDDEN, detail="Only chief can create expeditions")

    expedition = Expedition(
        title=payload.title,
        description=payload.description,
        start_at=normalize_datetime(payload.start_at),
        capacity=payload.capacity,
        chief_id=chief.id,
        status=ExpeditionStatus.draft,
    )
    db.add(expedition)
    db.commit()
    db.refresh(expedition)
    return expedition


async def invite_member_to_expedition(
    db: Session,
    expedition_id: int,
    payload: InviteMemberPayload,
    current_user: User,
) -> ExpeditionMember:
    expedition = get_expedition_or_404(db, expedition_id)
    if expedition.chief_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only expedition chief can invite members",
        )
    if expedition.status != ExpeditionStatus.draft:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Members can only be invited while expedition is draft",
        )

    invited_user = db.get(User, payload.user_id)
    if invited_user is None:
        raise HTTPException(status_code=status.HTTP_404_NOT_FOUND, detail="User not found")
    if invited_user.role != UserRole.member:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only users with member role can be invited",
        )

    existing = db.scalar(
        select(ExpeditionMember).where(
            ExpeditionMember.expedition_id == expedition_id,
            ExpeditionMember.user_id == payload.user_id,
        )
    )
    if existing:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Member already invited to this expedition",
        )

    member = ExpeditionMember(
        expedition_id=expedition_id,
        user_id=payload.user_id,
        state=MemberState.invited,
    )
    db.add(member)
    db.commit()
    db.refresh(member)

    await emit_expedition_event(
        db,
        expedition,
        "member_invited",
        {"user_id": payload.user_id, "state": cast(MemberState, cast(object, member.state)).value},
    )
    return member


async def confirm_member_invitation(
    db: Session,
    expedition_id: int,
    current_user: User,
) -> ExpeditionMember:
    expedition = get_expedition_or_404(db, expedition_id)
    if expedition.status != ExpeditionStatus.draft:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Confirmation is allowed only while expedition is draft",
        )

    membership: ExpeditionMember | None = db.scalar(
        select(ExpeditionMember).where(
            ExpeditionMember.expedition_id == expedition_id,
            ExpeditionMember.user_id == current_user.id,
        )
    )
    if membership is None:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only invited user can confirm participation",
        )
    if membership.state != MemberState.invited:
        raise HTTPException(
            status_code=status.HTTP_400_BAD_REQUEST,
            detail="Only invited -> confirmed transition is allowed",
        )

    membership.state = MemberState.confirmed
    membership.confirmed_at = utc_now()
    db.add(membership)
    db.commit()
    db.refresh(membership)

    await emit_expedition_event(
        db,
        expedition,
        "member_confirmed",
        {"user_id": current_user.id, "state": cast(MemberState, cast(object, membership.state)).value},
    )
    return membership


async def change_expedition_status(
    db: Session,
    expedition_id: int,
    payload: StatusUpdatePayload,
    current_user: User,
) -> Expedition:
    expedition = get_expedition_or_404(db, expedition_id)
    if expedition.chief_id != current_user.id:
        raise HTTPException(
            status_code=status.HTTP_403_FORBIDDEN,
            detail="Only expedition chief can change status",
        )

    validate_transition(expedition.status, payload.status)

    if expedition.status == ExpeditionStatus.ready and payload.status == ExpeditionStatus.active:
        validate_ready_to_active(db, expedition)
    if payload.status == ExpeditionStatus.finished:
        expedition.end_at = utc_now()

    expedition.status = payload.status
    db.add(expedition)
    db.commit()
    db.refresh(expedition)

    await emit_expedition_event(
        db,
        expedition,
        "expedition_status",
        {"status": cast(ExpeditionStatus, cast(object, expedition.status)).value},
    )
    return expedition
