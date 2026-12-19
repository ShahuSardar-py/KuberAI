"""FastAPI entry point:  uv run uvicorn kuberai.main:app --reload"""

from contextlib import asynccontextmanager

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from kuberai import __version__
from kuberai.api.routes import (
    accounts,
    alerts,
    bills,
    chat,
    clients,
    dashboard,
    health,
    ingestion,
    invoices,
    llm,
    metrics,
    transactions,
)
from kuberai.api.routes import settings as settings_route
from kuberai.compliance.service import reset_stale_analysis
from kuberai.config import get_settings
from kuberai.db.engine import init_models


@asynccontextmanager
async def lifespan(app: FastAPI):
    if get_settings().database_url:
        await init_models()
        await reset_stale_analysis()
    yield


def create_app() -> FastAPI:
    app = FastAPI(title="KuberAI", version=__version__, lifespan=lifespan)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000", "http://localhost:5173"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health.router)
    app.include_router(llm.router)
    app.include_router(chat.router)
    app.include_router(ingestion.router)
    app.include_router(metrics.router)
    app.include_router(accounts.router)
    app.include_router(clients.router)
    app.include_router(invoices.router)
    app.include_router(bills.router)
    app.include_router(dashboard.router)
    app.include_router(transactions.router)
    app.include_router(alerts.router)
    app.include_router(settings_route.router)
    return app


app = create_app()
