"""Business settings: currency, business name, GSTIN."""

from __future__ import annotations

from fastapi import APIRouter, HTTPException

from kuberai.db.engine import get_sessionmaker
from kuberai.settings.schema import Settings, SettingsIn
from kuberai.settings.service import get_settings_row, update_settings

router = APIRouter(prefix="/api/settings", tags=["settings"])


@router.get("", response_model=Settings)
async def get_settings() -> Settings:
    async with get_sessionmaker()() as session:
        return await get_settings_row(session)


@router.patch("", response_model=Settings)
async def patch_settings(body: SettingsIn) -> Settings:
    try:
        async with get_sessionmaker()() as session, session.begin():
            return await update_settings(session, body)
    except ValueError as exc:
        raise HTTPException(status_code=400, detail=str(exc)) from exc
