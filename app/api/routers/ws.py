from fastapi import APIRouter, Depends, Query, WebSocket, WebSocketDisconnect, status
from sqlalchemy.orm import Session

from app.security import AuthError, decode_access_token
from app.database import get_db
from app.services.auth_service import get_user_by_email
from app.ws_manager import ws_manager

router = APIRouter(tags=["ws"])


@router.websocket("/ws/expeditions")
async def expedition_ws(websocket: WebSocket, token: str = Query(default=""), db: Session = Depends(get_db)) -> None:
    if not token:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    try:
        email = decode_access_token(token)
    except AuthError:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    user = get_user_by_email(db, email)
    if user is None:
        await websocket.close(code=status.WS_1008_POLICY_VIOLATION)
        return

    await ws_manager.connect(user.id, websocket)
    try:
        while True:
            await websocket.receive_text()
    except WebSocketDisconnect:
        ws_manager.disconnect(user.id, websocket)
