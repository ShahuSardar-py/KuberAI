"""Pydantic shapes for a client."""

from __future__ import annotations

from datetime import datetime

from pydantic import BaseModel, field_validator


class Client(BaseModel):
    id: str
    name: str
    email: str | None
    phone: str | None
    gstin: str | None
    billing_address: str | None
    notes: str | None
    created_at: datetime


class ClientIn(BaseModel):
    name: str
    email: str | None = None
    phone: str | None = None
    gstin: str | None = None
    billing_address: str | None = None
    notes: str | None = None

    @field_validator("name")
    @classmethod
    def name_not_blank(cls, v: str) -> str:
        v = v.strip()
        if not v:
            raise ValueError("Client name must not be empty")
        return v
