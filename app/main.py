from fastapi import FastAPI

from app.api.routers.auth import router as auth_router
from app.api.routers.expeditions import router as expeditions_router
from app.api.routers.ws import router as ws_router

app = FastAPI(title="Expedition Service")
app.include_router(auth_router)
app.include_router(expeditions_router)
app.include_router(ws_router)
