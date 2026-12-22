import asyncio
import logging
import sys
from contextlib import asynccontextmanager
from pathlib import Path

from fastapi import FastAPI, Request
from fastapi.middleware.cors import CORSMiddleware
from fastapi.responses import JSONResponse

ROOT_DIR = Path(__file__).resolve().parent.parent.parent
if str(ROOT_DIR) not in sys.path:
    sys.path.insert(0, str(ROOT_DIR))

import app.models  # noqa: F401
from app.api.agent import router as agent_router
from app.api.auth import router as auth_router
from app.api.commerce import router as commerce_router
from app.core.config import get_settings
from app.database.base import Base, SessionLocal, engine
from app.services.guardrails import GuardrailError
from app.services.order_service import advance_simulated_orders
from mcp_server.server import create_mcp_asgi_app, mcp_server

logger = logging.getLogger("twiggy_genie")


async def _order_simulator_loop(interval_seconds: int) -> None:
    while True:
        await asyncio.sleep(interval_seconds)
        try:
            with SessionLocal() as db:
                advance_simulated_orders(db)
        except Exception as exc:
            logger.warning("Order simulator tick error: %s", exc)


@asynccontextmanager
async def lifespan(_app: FastAPI):
    settings = get_settings()
    Base.metadata.create_all(bind=engine)
    task = asyncio.create_task(_order_simulator_loop(settings.ORDER_SIMULATOR_INTERVAL_SECONDS))
    async with mcp_server.session_manager.run():
        try:
            yield
        finally:
            task.cancel()
            try:
                await task
            except asyncio.CancelledError:
                pass


def create_app() -> FastAPI:
    settings = get_settings()
    app = FastAPI(
        title="Twiggy Genie Commerce API",
        version="1.0.0",
        lifespan=lifespan,
    )

    app.add_middleware(
        CORSMiddleware,
        allow_origins=settings.CORS_ORIGINS,
        allow_origin_regex=settings.CORS_ORIGIN_REGEX,
        allow_credentials=True,
        allow_methods=["*"],
        allow_headers=["*"],
    )

    @app.exception_handler(GuardrailError)
    async def guardrail_exception_handler(_request: Request, exc: GuardrailError) -> JSONResponse:
        return JSONResponse(
            status_code=exc.status_code,
            content={"detail": exc.message, "code": exc.code},
        )

    @app.get("/health")
    def health() -> dict:
        return {"status": "ok", "service": "twiggy-genie-backend"}

    app.include_router(auth_router)
    app.include_router(commerce_router)
    app.include_router(agent_router)
    app.mount("/", create_mcp_asgi_app())
    return app


app = create_app()
