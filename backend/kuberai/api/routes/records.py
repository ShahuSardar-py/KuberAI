"""Read access to ingested records (verification/listing for the frontend)."""

from __future__ import annotations

from fastapi import APIRouter
from sqlalchemy import select

from kuberai.db.engine import get_sessionmaker
from kuberai.db.models import records as records_table

router = APIRouter(prefix="/api", tags=["records"])


@router.get("/records")
async def list_records(limit: int = 200) -> list[dict]:
    sm = get_sessionmaker()
    async with sm() as session:
        rows = (
            await session.execute(
                select(records_table).order_by(records_table.c.date.desc()).limit(limit)
            )
        ).mappings().all()
    return [
        {**r, "id": str(r["id"]), "date": r["date"].isoformat(), "amount": str(r["amount"]),
         "gst_amount": str(r["gst_amount"]) if r["gst_amount"] is not None else None,
         "tds_amount": str(r["tds_amount"]) if r["tds_amount"] is not None else None,
         "due_date": r["due_date"].isoformat() if r["due_date"] else None,
         "paid_date": r["paid_date"].isoformat() if r["paid_date"] else None,
         "created_at": r["created_at"].isoformat()}
        for r in rows
    ]
