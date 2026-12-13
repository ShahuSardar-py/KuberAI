"""FastAPI entry point:  uv run uvicorn kuberai.main:app --reload"""

from fastapi import FastAPI
from fastapi.middleware.cors import CORSMiddleware

from kuberai import __version__
from kuberai.api.routes import chat, health, llm


def create_app() -> FastAPI:
    app = FastAPI(title="KuberAI", version=__version__)
    app.add_middleware(
        CORSMiddleware,
        allow_origins=["http://localhost:3000", "http://localhost:5173"],
        allow_methods=["*"],
        allow_headers=["*"],
    )
    app.include_router(health.router)
    app.include_router(llm.router)
    app.include_router(chat.router)
    return app


app = create_app()
