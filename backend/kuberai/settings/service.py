"""Read and update the singleton settings row."""

from __future__ import annotations

from datetime import date

from sqlalchemy import select, update
from sqlalchemy.ext.asyncio import AsyncSession

from kuberai.db.models import settings
from kuberai.settings.fiscal import financial_year
from kuberai.settings.schema import Settings, SettingsIn


def _build(name: str, currency: str, gstin: str | None, fy_start_month: int, today: date | None = None) -> Settings:
    label, start, end = financial_year(today or date.today(), fy_start_month)
    return Settings(
        business_name=name, base_currency=currency, gstin=gstin, fy_start_month=fy_start_month,
        financial_year=label, financial_year_start=start, financial_year_end=end,
    )


async def get_settings_row(session: AsyncSession) -> Settings:
    row = (await session.execute(
        select(settings.c.business_name, settings.c.base_currency, settings.c.gstin, settings.c.fy_start_month)
        .where(settings.c.tenant_id == "default", settings.c.workspace_id == "default")
    )).first()
    if row is None:  # migration should have seeded it, but be safe
        return _build("My Business", "INR", None, 4)
    return _build(row.business_name, row.base_currency, row.gstin, row.fy_start_month)


async def update_settings(session: AsyncSession, body: SettingsIn) -> Settings:
    values = {}
    if body.business_name is not None:
        values["business_name"] = body.business_name
    if body.base_currency is not None:
        values["base_currency"] = body.base_currency
    if body.gstin is not None:
        values["gstin"] = None if body.gstin == "" else body.gstin
    if body.fy_start_month is not None:
        values["fy_start_month"] = body.fy_start_month
    if values:
        await session.execute(update(settings).where(
            settings.c.tenant_id == "default", settings.c.workspace_id == "default").values(**values))
    return await get_settings_row(session)
