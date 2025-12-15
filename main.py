import os
from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware
from app.core.config import settings

from app.api.v1.auth import router as auth_router
from app.api.v1.users import router as users_router
from app.api.v1.chats import router as chats_router
from app.api.v1.ws import router as ws_router
from app.api.v1.admin_roles import router as admin_roles_router
from app.api.v1.admin_users import router as admin_users_router

from app.db.session import setup_sqlite_pragmas

def create_app() -> FastAPI:
    app = FastAPI(title="TK Chat Backend", version="0.1.0")

    app.add_middleware(
        CORSMiddleware,
        allow_origins=[o.strip() for o in settings.CORS_ORIGINS.split(",")],
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.on_event("startup")
    async def _startup():
        await setup_sqlite_pragmas()

    @app.get("/health")
    async def health():
        return {"status": "ok"}

    app.include_router(auth_router, prefix="/api/v1")
    app.include_router(users_router, prefix="/api/v1")
    app.include_router(chats_router, prefix="/api/v1")
    app.include_router(ws_router)

    #admin
    app.include_router(admin_roles_router, prefix="/api/v1")
    app.include_router(admin_users_router, prefix="/api/v1")
    return app

app = create_app()
