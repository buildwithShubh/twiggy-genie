"""Commerce API + MCP endpoint + Genie chat, served by one ASGI app."""
import asyncio
import contextlib
import logging

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse
from sqlalchemy import text

from backend.app.api import admin, auth, chat, commerce, public
from backend.app.config import get_settings
from backend.app.database.session import session_scope
from backend.app.services import bootstrap, simulator
from backend.app.services.errors import DomainError
from mcp_server.server import build_app, build_server

logging.basicConfig(level=logging.INFO, format="%(asctime)s %(levelname)s %(name)s: %(message)s")
logging.getLogger("httpx").setLevel(logging.WARNING)


def create_app() -> FastAPI:
    mcp_server = build_server()
    mcp_app = build_app(mcp_server)

    @contextlib.asynccontextmanager
    async def lifespan(_: FastAPI):
        bootstrap.ensure_admin()
        async with mcp_server.session_manager.run():
            task = asyncio.create_task(simulator.run())
            try:
                yield
            finally:
                task.cancel()
                with contextlib.suppress(asyncio.CancelledError):
                    await task

    app = FastAPI(title="Twiggy Genie API", version="1.0.0", lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware, allow_methods=["*"], allow_headers=["*"], expose_headers=["Mcp-Session-Id"],
        allow_origins=[o.strip() for o in get_settings().cors_origins.split(",") if o.strip()])

    @app.exception_handler(DomainError)
    async def domain_error(_: Request, exc: DomainError):
        return JSONResponse(status_code=exc.http_status,
                            content={"error": {"code": exc.code, "message": exc.message, "details": exc.details}})

    @app.get("/health", tags=["ops"])
    def health():
        with session_scope() as db:
            db.execute(text("SELECT 1"))
        return {"status": "ok", "planner": "llm" if get_settings().llm_enabled else "rules"}

    app.include_router(auth.router)
    app.include_router(commerce.router)
    app.include_router(chat.router)
    app.include_router(public.router)
    app.include_router(admin.router)
    app.mount("/", mcp_app)  # provides /mcp; must stay last
    return app


app = create_app()
