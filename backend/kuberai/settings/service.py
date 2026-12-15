"""Read and update the singleton settings row."""

from __future__ import annotations

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from kuberai.db.models import settings
from kuberai.settings.schema import Settings, SettingsIn


async def get_settings_row(session: AsyncSession) -> Settings:
    row = (await session.execute(
        select(settings.c.business_name, settings.c.base_currency, settings.c.gstin)
        .where(settings.c.tenant_id == "default", settings.c.workspace_id == "default")
    )).first()
    if row is None:  # migration should have seeded it, but be safe
        return Settings(business_name="My Business", base_currency="INR", gstin=None)
    return Settings(business_name=row.business_name, base_currency=row.base_currency, gstin=row.gstin)


async def update_settings(session: AsyncSession, body: SettingsIn) -> Settings:
    values = {}
    if body.business_name is not None:
        values["business_name"] = body.business_name
    if body.base_currency is not None:
        values["base_currency"] = body.base_currency
    if body.gstin is not None:
        values["gstin"] = None if body.gstin == "" else body.gstin
    if values:
        await session.execute(update(settings).where(
            settings.c.tenant_id == "default", settings.c.workspace_id == "default").values(**values))
    return await get_settings_row(session)
