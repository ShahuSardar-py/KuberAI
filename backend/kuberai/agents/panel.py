"""The dashboard agent: a request in words -> a PanelSpec.

It never sees ledger rows and never writes SQL or chart code. One model call,
plus one retry if the spec does not validate.
"""

from __future__ import annotations

import json
import logging
import re
from datetime import date

from langchain_core.messages import AIMessage, HumanMessage, SystemMessage

from kuberai.agents.specialists.base import LLMFactory
from kuberai.dashboard.spec import PanelSpec
from kuberai.llm.client import get_chat_model
from kuberai.llm.models import ModelRole

logger = logging.getLogger(__name__)

PROMPT = """You turn a request for a graph or KPI into JSON. Reply with ONE JSON object and nothing else.

Fields:
  "title": short heading
  "chart": "bar" | "line" | "pie" | "kpi" | "table"   (line is only for month; kpi is a single number)
  "measure": "sum_amount" | "count" | "sum_gst" | "sum_tds"
  "group_by": "month" | "category" | "party" | "status" | "none"   (party = client or vendor)
  "filters": {"type": [...], "party": text, "category": text, "status": [...],
              "date_from": "YYYY-MM-DD", "date_to": "YYYY-MM-DD"}   (include only what is asked)
  "range": "all" | "this_month" | "last_month" | "this_quarter" | "this_year" | "this_fy" | "last_12_months"

Record types: "invoice" is money from a client (revenue, sales, clients). "bill" and "expense" are
money we spend (spend, cost, vendors). Status values: paid, due, overdue, pending.

If the request cannot be expressed with these fields (profit, margins, forecasts, ratios), reply
{"unsupported": "what is missing"}.

Request: pie chart of all the clients by revenue we get from them
{"title": "Revenue by client", "chart": "pie", "measure": "sum_amount", "group_by": "party",
 "filters": {"type": ["invoice"]}, "range": "all"}
Request: monthly spend on cloud this year
{"title": "Cloud spend by month", "chart": "line", "measure": "sum_amount", "group_by": "month",
 "filters": {"type": ["bill", "expense"], "category": "cloud"}, "range": "this_year"}"""


class PanelError(ValueError):
    """The request could not be turned into a panel; the message is for the user."""


def _parse(text: str) -> PanelSpec:
    match = re.search(r"\{.*\}", text, re.DOTALL)
    if not match:
        raise ValueError("the reply contained no JSON object")
    body = json.loads(match.group(0))
    if "unsupported" in body:
        raise PanelError(f"I can't build that yet: {body['unsupported']}")
    return PanelSpec.model_validate(body)


async def make_spec(
    request: str, previous: PanelSpec | None = None,
    categories: list[str] | None = None, llm_factory: LLMFactory = get_chat_model,
) -> PanelSpec:
    system = f"{PROMPT}\n\nToday is {date.today().isoformat()}."
    if categories:
        system += "\nCategories in use: " + ", ".join(categories)
    if previous:
        system += ("\n\nThe user is looking at this panel. If the request changes it, return the "
                   f"full updated JSON; otherwise start fresh:\n{previous.model_dump_json()}")
    llm = llm_factory(ModelRole.ANALYST)
    msgs = [SystemMessage(content=system), HumanMessage(content=f"Request: {request}")]
    for _attempt in range(2):
        text = str((await llm.ainvoke(msgs)).content)
        try:
            return _parse(text)
        except PanelError:
            raise
        except ValueError as e:  # bad JSON or a value outside the vocabulary
            logger.warning("Invalid panel spec: %r", text, exc_info=True)
            msgs += [AIMessage(content=text),
                     HumanMessage(content=f"Invalid: {str(e)[:300]}\nReply with corrected JSON only.")]
    raise PanelError("I couldn't turn that into a graph. Try naming what to measure and group by.")
