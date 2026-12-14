"""Specialist agents. To add one: write a Specialist spec and add it to SPECIALISTS."""

from kuberai.agents.specialists.analyst import ANALYST
from kuberai.agents.specialists.base import Specialist, make_specialist_node
from kuberai.agents.specialists.dashboard import DASHBOARD

SPECIALISTS: list[Specialist] = [ANALYST, DASHBOARD]

__all__ = ["SPECIALISTS", "Specialist", "make_specialist_node"]
