from sqlalchemy import select
from sqlalchemy.orm import Session

from app.models import Expedition, ExpeditionMember
from app.ws_manager import ws_manager


async def emit_expedition_event(db: Session, expedition: Expedition, event: str, data: dict) -> None:
    member_ids = db.scalars(
        select(ExpeditionMember.user_id).where(ExpeditionMember.expedition_id == expedition.id)
    ).all()
    allowed = set(member_ids)
    allowed.add(expedition.chief_id)
    await ws_manager.broadcast(allowed, event, expedition.id, data)
