"""Runs the rule engine on records no scan has seen, stores the findings, and queues the LLM.

Scanning is idempotent: a finding's fingerprint is unique, so scanning twice raises nothing new and
a dismissed alert stays dismissed. A record is marked scanned only in the same transaction that
stores its findings, so a failed scan is retried on the next record change.
"""

from __future__ import annotations

import asyncio
import logging
from datetime import date
from decimal import Decimal

from sqlalchemy import case, select, text, update
from sqlalchemy.dialects.postgresql import insert as pg_insert
from sqlalchemy.ext.asyncio import AsyncSession

from kuberai.accounts.service import list_accounts
from kuberai.compliance import analysis
from kuberai.compliance.rules import Record, scan
from kuberai.compliance.schema import Alert, AlertSummary
from kuberai.db.engine import get_sessionmaker
from kuberai.db.models import alerts, transactions
from kuberai.invoices.service import list_invoices
from kuberai.ledger.query import run_query
from kuberai.metrics.snapshots import get_dashboard_metrics

logger = logging.getLogger(__name__)

LEDGER = text(
    "SELECT id, date, direction, amount, party, category, account, reference, notes, gst_amount, tds_amount "
    "FROM ledger"
)
_tasks: set[asyncio.Task] = set()  # keeps background analysis from being garbage-collected mid-run


def _record(row) -> Record:
    return Record(
        id=str(row.id), date=row.date, direction=row.direction, amount=Decimal(row.amount),
        party=row.party, category=row.category, account=row.account, reference=row.reference,
        notes=row.notes, gst_amount=row.gst_amount, tds_amount=row.tds_amount,
    )


async def scan_new(session: AsyncSession, rescan_all: bool = False, today: date | None = None) -> list[str]:
    """Scan unscanned records; return the ids of the alerts raised, most severe first."""
    if rescan_all:
        await session.execute(update(transactions).values(scanned_at=None))
    fresh = {str(i) for i in (await session.execute(
        select(transactions.c.id).where(transactions.c.scanned_at.is_(None)))).scalars()}
    if not fresh:
        return []
    history = [_record(r) for r in (await session.execute(LEDGER)).all()]
    findings = scan([r for r in history if r.id in fresh], history, today or date.today())
    raised: list[str] = []
    if findings:
        by_fingerprint = {f.fingerprint: f for f in findings}
        inserted = (await session.execute(
            pg_insert(alerts).values([
                {"transaction_id": f.transaction_id, "rule": f.rule, "severity": f.severity,
                 "title": f.title, "evidence": f.evidence, "fingerprint": f.fingerprint}
                for f in findings
            ]).on_conflict_do_nothing(index_elements=["tenant_id", "workspace_id", "fingerprint"])
            .returning(alerts.c.id, alerts.c.fingerprint)
        )).all()
        order = {fp: n for n, fp in enumerate(by_fingerprint)}
        raised = [str(i) for i, fp in sorted(inserted, key=lambda r: order[r.fingerprint])]
    await session.execute(
        update(transactions).where(transactions.c.id.in_(list(fresh))).values(scanned_at=text("now()")))
    return raised


async def scan_new_records(rescan_all: bool = False) -> int:
    """Called after every change to the records. Never raises: a broken scan must not fail a save.
    The LLM is not involved; the user sends an alert to KuberAI when they want it investigated."""
    try:
        async with get_sessionmaker()() as session, session.begin():
            return len(await scan_new(session, rescan_all))
    except Exception:
        logger.warning("Compliance scan failed", exc_info=True)
        return 0


async def start_analysis(
    alert_id: str, llm: analysis.LLM = analysis.llm_chat, query_runner: analysis.QueryRunner = run_query,
) -> None:
    """Mark the alert pending now (so the UI shows it) and investigate it in the background.
    Asking again while one is running does nothing."""
    async with get_sessionmaker()() as session, session.begin():
        claimed = (await session.execute(
            update(alerts).where(alerts.c.id == alert_id, alerts.c.analysis_status != "pending")
            .values(analysis_status="pending").returning(alerts.c.id))).first()
    if claimed is None:
        return
    task = asyncio.create_task(analyze_alert(alert_id, llm, query_runner))
    _tasks.add(task)
    task.add_done_callback(_tasks.discard)


async def _context(session: AsyncSession, party: str) -> str:
    """Balances, dashboard figures and the party's open invoices. Each part is optional: if one
    cannot be read the review still goes ahead with the rest."""
    balances, dashboard, open_invoices = [], None, []
    try:
        balances = [(a.name, a.current_balance) for a in await list_accounts(session)]
    except Exception:
        logger.warning("Alert context: balances unavailable", exc_info=True)
    try:
        from kuberai.agents.orchestrator import format_metrics

        dashboard = format_metrics(await get_dashboard_metrics())
    except Exception:
        logger.warning("Alert context: dashboard figures unavailable", exc_info=True)
    try:
        open_invoices = [
            f"{i.invoice_number}: {i.amount:,.2f}, due {i.due_date}, {i.status}, "
            f"{i.linkable:,.2f} still to be paid"
            for i in await list_invoices(session)
            if party and i.client_name.strip().lower() == party and i.status not in ("paid", "cancelled")
        ]
    except Exception:
        logger.warning("Alert context: invoices unavailable", exc_info=True)
    return analysis.build_context(balances, dashboard, open_invoices)


async def analyze_alert(
    alert_id: str, llm: analysis.LLM = analysis.llm_chat, query_runner: analysis.QueryRunner = run_query,
) -> None:
    sm = get_sessionmaker()
    try:
        async with sm() as session:
            row = (await session.execute(select(alerts).where(alerts.c.id == alert_id))).mappings().first()
            if row is None:
                return
            ledger = {str(r.id): dict(r._mapping) for r in (await session.execute(LEDGER)).all()}
            record = ledger.get(str(row["transaction_id"]))
            if record is None:
                return
            party = (record["party"] or "").strip().lower()
            context = await _context(session, party)
        others = sorted(
            (r for r in ledger.values() if party and (r["party"] or "").strip().lower() == party
             and r["id"] != record["id"]),
            key=lambda r: r["date"], reverse=True)
        related = ledger.get(str(row["evidence"].get("other_record")))
        facts = analysis.build_facts(dict(row), record, others, related)
        values = {"analysis": await analysis.investigate(facts, context, llm, query_runner),
                  "analysis_status": "done"}
    except Exception:
        logger.warning("Alert analysis failed for %s", alert_id, exc_info=True)
        values = {"analysis_status": "failed"}
    async with sm() as session, session.begin():
        await session.execute(update(alerts).where(alerts.c.id == alert_id).values(**values))


async def reset_stale_analysis() -> None:
    """Analysis queued before a restart will never finish; let it be requested again."""
    async with get_sessionmaker()() as session, session.begin():
        await session.execute(
            update(alerts).where(alerts.c.analysis_status == "pending").values(analysis_status="failed"))


_SEVERITY = case({"high": 0, "medium": 1}, value=alerts.c.severity, else_=2)


async def list_alerts(session: AsyncSession) -> list[Alert]:
    rows = (await session.execute(
        select(alerts).order_by(_SEVERITY, alerts.c.created_at.desc()).limit(500))).mappings().all()
    ledger = {str(r.id): r for r in (await session.execute(LEDGER)).all()}
    out = []
    for r in rows:
        rec = ledger.get(str(r["transaction_id"]))
        if rec is None:
            continue
        out.append(Alert(
            id=str(r["id"]), transaction_id=str(r["transaction_id"]), rule=r["rule"], severity=r["severity"],
            title=r["title"], evidence=r["evidence"], status=r["status"], analysis=r["analysis"],
            analysis_status=r["analysis_status"], created_at=r["created_at"], date=rec.date,
            direction=rec.direction, amount=float(rec.amount), party=rec.party, account=rec.account,
            category=rec.category,
        ))
    return out


async def summary(session: AsyncSession) -> AlertSummary:
    rows = (await session.execute(select(alerts.c.severity, alerts.c.status, alerts.c.analysis_status))).all()
    return AlertSummary(
        open=sum(1 for s, st, _ in rows if st == "open"),
        high=sum(1 for s, st, _ in rows if st == "open" and s == "high"),
        analysing=sum(1 for _, _, a in rows if a == "pending"),
    )


async def set_status(session: AsyncSession, alert_id: str, status: str) -> None:
    done = await session.execute(update(alerts).where(alerts.c.id == alert_id).values(status=status))
    if done.rowcount == 0:
        raise ValueError("Alert not found")
