"""Specialist agents. To add one: write a Specialist spec and add it to SPECIALISTS."""

from kuberai.agents.specialists.base import Specialist, make_specialist_node
from kuberai.agents.specialists.cashflow import CASHFLOW
from kuberai.agents.specialists.dashboard import DASHBOARD
from kuberai.agents.specialists.records import RECORDS
from kuberai.agents.specialists.spend import SPEND

SPECIALISTS: list[Specialist] = [CASHFLOW, SPEND, RECORDS, DASHBOARD]

__all__ = ["SPECIALISTS", "Specialist", "make_specialist_node"]
