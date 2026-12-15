from __future__ import annotations

from datetime import date, datetime
from typing import Literal

from pydantic import BaseModel

Status = Literal["open", "acknowledged", "dismissed"]


class Alert(BaseModel):
    id: str
    transaction_id: str
    rule: str
    severity: Literal["low", "medium", "high"]
    title: str
    evidence: dict
    status: Status
    analysis: str | None
    analysis_status: Literal["none", "pending", "done", "failed"]
    created_at: datetime
    # the record it is about
    date: date
    direction: str
    amount: float
    party: str | None
    account: str | None
    category: str | None


class AlertSummary(BaseModel):
    open: int
    high: int
    analysing: int


class StatusIn(BaseModel):
    status: Status


class ScanResult(BaseModel):
    new_alerts: int
