"""The rule engine: records in, findings out. Pure functions, no database, no LLM.

`scan` looks at the candidate records (the ones not scanned yet) against the whole history
for context. Thresholds are defaults for a small Indian business, not legal advice: the TDS
and cash limits in particular change with the Finance Act, so confirm them with your CA.
"""

from __future__ import annotations

import re
from collections import defaultdict
from collections.abc import Callable, Sequence
from dataclasses import dataclass, field
from datetime import date, timedelta
from decimal import Decimal
from statistics import median

HIGH, MEDIUM, LOW = "high", "medium", "low"
SEVERITY_ORDER = {HIGH: 0, MEDIUM: 1, LOW: 2}


@dataclass(frozen=True)
class Record:
    id: str
    date: date
    direction: str  # credit | debit
    amount: Decimal  # always positive
    party: str | None = None
    category: str | None = None
    account: str | None = None
    reference: str | None = None
    notes: str | None = None
    gst_amount: Decimal | None = None
    tds_amount: Decimal | None = None


@dataclass(frozen=True)
class Finding:
    rule: str
    severity: str
    transaction_id: str
    title: str
    evidence: dict
    fingerprint: str


@dataclass(frozen=True)
class Thresholds:
    cash_limit: Decimal = Decimal(10_000)  # s.40A(3): cash paid to one person in a day
    tds_min: Decimal = Decimal(30_000)  # below this a single payment rarely needs TDS
    duplicate_days: int = 3
    outlier_min_history: int = 5  # earlier records with the party before "unusual" means anything
    outlier_factor: Decimal = Decimal(3)
    outlier_min_gap: Decimal = Decimal(5_000)  # ...and it must be this much above the usual
    new_party_min_amount: Decimal = Decimal(100_000)
    new_party_min_history: int = 20  # a ledger this small has too many "new" parties to flag
    large_credit_min: Decimal = Decimal(100_000)  # money in from a party never seen before
    extreme_factor: Decimal = Decimal(20)  # a record this many times the biggest other record
    extreme_min: Decimal = Decimal(100_000)  # ...and at least this large
    extreme_min_history: int = 3  # other records needed before "biggest so far" means anything
    missing_party_min: Decimal = Decimal(10_000)
    future_days: int = 1
    gst_slabs: tuple[Decimal, ...] = field(
        default=(Decimal("0.05"), Decimal("0.12"), Decimal("0.18"), Decimal("0.28")))
    gst_tolerance: Decimal = Decimal("0.005")


# Category or note wording -> the TDS section it usually falls under.
TDS_HINTS: tuple[tuple[re.Pattern, str], ...] = (
    (re.compile(r"\b(professional|consult|legal|audit|advisory|freelanc|technical)", re.IGNORECASE), "194J"),
    (re.compile(r"\b(contract|labou?r|subcontract)", re.IGNORECASE), "194C"),
    (re.compile(r"\b(rent|lease)\b", re.IGNORECASE), "194I"),
    (re.compile(r"\b(commission|brokerage)", re.IGNORECASE), "194H"),
)
CASH = re.compile(r"\bcash\b", re.IGNORECASE)


def _key(party: str | None) -> str | None:
    key = (party or "").strip().lower()
    return key or None


def _money(x: Decimal) -> float:
    return float(round(x, 2))


class Context:
    """Indexes over the full history, built once per scan."""

    def __init__(self, history: Sequence[Record], today: date, t: Thresholds):
        self.history = history
        self.today = today
        self.t = t
        self.by_party: dict[str, list[Record]] = defaultdict(list)
        for r in history:
            if key := _key(r.party):
                self.by_party[key].append(r)


Rule = Callable[[Record, Context], Finding | None]


def duplicate_payment(r: Record, ctx: Context) -> Finding | None:
    window = timedelta(days=ctx.t.duplicate_days)
    key = _key(r.party)
    twins = [
        o for o in ctx.history
        if o.id != r.id and o.direction == r.direction and o.amount == r.amount
        and abs(o.date - r.date) <= window
        and ((key is not None and _key(o.party) == key)
             or (r.reference and o.reference and o.reference.strip().lower() == r.reference.strip().lower()))
    ]
    if not twins:
        return None
    twin = min(twins, key=lambda o: (abs(o.date - r.date), o.id))
    pair = "|".join(sorted([r.id, twin.id]))
    what = "payment" if r.direction == "debit" else "receipt"
    return Finding(
        "duplicate_payment", HIGH if r.direction == "debit" else MEDIUM, r.id,
        f"Possible duplicate {what}: {_money(r.amount):,.2f} to {r.party or 'the same reference'} "
        f"also appears on {twin.date.isoformat()}",
        {"amount": _money(r.amount), "other_record": twin.id, "other_date": twin.date.isoformat(),
         "days_apart": abs((twin.date - r.date).days), "party": r.party},
        f"duplicate_payment:{pair}",
    )


def unusual_amount(r: Record, ctx: Context) -> Finding | None:
    key = _key(r.party)
    if key is None:
        return None
    earlier = [o.amount for o in ctx.by_party[key] if o.id != r.id and o.direction == r.direction]
    if len(earlier) < ctx.t.outlier_min_history:
        return None
    usual = median(earlier)
    if r.amount < usual * ctx.t.outlier_factor or r.amount - usual < ctx.t.outlier_min_gap:
        return None
    ratio = r.amount / usual if usual else Decimal(0)
    return Finding(
        "unusual_amount", HIGH if ratio >= 10 else MEDIUM, r.id,
        f"{r.party}: {_money(r.amount):,.2f} is {float(ratio):.1f}x the usual {_money(usual):,.2f}",
        {"amount": _money(r.amount), "usual_amount": _money(usual), "times_usual": round(float(ratio), 1),
         "earlier_records": len(earlier), "party": r.party},
        f"unusual_amount:{r.id}",
    )


def cash_payment(r: Record, ctx: Context) -> Finding | None:
    if r.direction != "debit" or r.amount <= ctx.t.cash_limit:
        return None
    text = " ".join(filter(None, (r.notes, r.reference, r.category)))
    if not CASH.search(text):
        return None
    return Finding(
        "cash_payment", HIGH, r.id,
        f"Cash payment of {_money(r.amount):,.2f} is above the {_money(ctx.t.cash_limit):,.0f} "
        "limit (section 40A(3)): the expense may be disallowed",
        {"amount": _money(r.amount), "limit": _money(ctx.t.cash_limit), "party": r.party},
        f"cash_payment:{r.id}",
    )


def tds_missing(r: Record, ctx: Context) -> Finding | None:
    if r.direction != "debit" or r.amount < ctx.t.tds_min or (r.tds_amount or 0) > 0:
        return None
    text = " ".join(filter(None, (r.category, r.notes)))
    section = next((s for pattern, s in TDS_HINTS if pattern.search(text)), None)
    if section is None:
        return None
    return Finding(
        "tds_missing", MEDIUM, r.id,
        f"{_money(r.amount):,.2f} looks like a section {section} payment but no TDS is recorded",
        {"amount": _money(r.amount), "section_hint": section, "category": r.category, "party": r.party},
        f"tds_missing:{r.id}",
    )


def gst_mismatch(r: Record, ctx: Context) -> Finding | None:
    gst = r.gst_amount
    if not gst or gst <= 0:
        return None

    def near_slab(rate: Decimal) -> bool:
        return any(abs(rate - s) <= ctx.t.gst_tolerance for s in ctx.t.gst_slabs)

    on_base = gst / r.amount  # the amount excludes GST
    on_gross = gst / (r.amount - gst) if r.amount > gst else None  # the amount includes GST
    if near_slab(on_base) or (on_gross is not None and near_slab(on_gross)):
        return None
    return Finding(
        "gst_mismatch", MEDIUM, r.id,
        f"GST of {_money(gst):,.2f} on {_money(r.amount):,.2f} matches no standard rate (5/12/18/28%)",
        {"amount": _money(r.amount), "gst_amount": _money(gst),
         "rate_if_amount_excludes_gst": round(float(on_base) * 100, 2),
         "rate_if_amount_includes_gst": None if on_gross is None else round(float(on_gross) * 100, 2),
         "party": r.party},
        f"gst_mismatch:{r.id}",
    )


def new_party_large(r: Record, ctx: Context) -> Finding | None:
    key = _key(r.party)
    if (r.direction != "debit" or key is None or r.amount < ctx.t.new_party_min_amount
            or len(ctx.history) < ctx.t.new_party_min_history):
        return None
    if any(o.id != r.id and o.date <= r.date for o in ctx.by_party[key]):
        return None
    return Finding(
        "new_party_large", MEDIUM, r.id,
        f"First payment to {r.party} is large: {_money(r.amount):,.2f}",
        {"amount": _money(r.amount), "party": r.party},
        f"new_party_large:{r.id}",
    )


def large_credit_new_party(r: Record, ctx: Context) -> Finding | None:
    """Unlike the debit rule this needs no minimum history: a big receipt from a stranger is worth
    a look even in a young ledger (source of funds, a mistyped amount, a wrong party)."""
    key = _key(r.party)
    if r.direction != "credit" or key is None or r.amount < ctx.t.large_credit_min:
        return None
    if any(o.id != r.id and o.date <= r.date for o in ctx.by_party[key]):
        return None
    return Finding(
        "large_credit_new_party", HIGH if r.amount >= ctx.t.large_credit_min * 10 else MEDIUM, r.id,
        f"Large receipt from a new party: {_money(r.amount):,.2f} from {r.party}, first record for them",
        {"amount": _money(r.amount), "party": r.party},
        f"large_credit_new_party:{r.id}",
    )


def extreme_amount(r: Record, ctx: Context) -> Finding | None:
    """Catches typo-sized entries (an extra zero) whoever the party is, even with little history."""
    others = [o.amount for o in ctx.history if o.id != r.id]
    if len(others) < ctx.t.extreme_min_history or r.amount < ctx.t.extreme_min:
        return None
    biggest = max(others)
    if r.amount < biggest * ctx.t.extreme_factor:
        return None
    return Finding(
        "extreme_amount", HIGH, r.id,
        f"{_money(r.amount):,.2f} is {float(r.amount / biggest):,.0f}x the largest other record "
        f"({_money(biggest):,.2f})",
        {"amount": _money(r.amount), "largest_other": _money(biggest),
         "times_largest": round(float(r.amount / biggest), 1), "other_records": len(others),
         "party": r.party},
        f"extreme_amount:{r.id}",
    )


def missing_party(r: Record, ctx: Context) -> Finding | None:
    if r.direction != "debit" or _key(r.party) or r.amount < ctx.t.missing_party_min:
        return None
    return Finding(
        "missing_party", LOW, r.id,
        f"{_money(r.amount):,.2f} paid out with no party recorded",
        {"amount": _money(r.amount)},
        f"missing_party:{r.id}",
    )


def future_dated(r: Record, ctx: Context) -> Finding | None:
    if r.date <= ctx.today + timedelta(days=ctx.t.future_days):
        return None
    return Finding(
        "future_dated", LOW, r.id,
        f"Record is dated {r.date.isoformat()}, in the future",
        {"date": r.date.isoformat(), "today": ctx.today.isoformat(), "amount": _money(r.amount),
         "party": r.party},
        f"future_dated:{r.id}",
    )


RULES: tuple[Rule, ...] = (
    duplicate_payment, unusual_amount, cash_payment, tds_missing, gst_mismatch,
    new_party_large, large_credit_new_party, extreme_amount, missing_party, future_dated,
)


def scan(
    candidates: Sequence[Record], history: Sequence[Record], today: date,
    thresholds: Thresholds | None = None,
) -> list[Finding]:
    """Findings for `candidates`, judged against `history` (which includes them).
    Most severe first; a finding with a fingerprint already seen in this call is dropped, so
    a duplicate pair raises one alert even when both records are candidates."""
    ctx = Context(history, today, thresholds or Thresholds())
    seen: set[str] = set()
    out: list[Finding] = []
    for record in candidates:
        for rule in RULES:
            finding = rule(record, ctx)
            if finding and finding.fingerprint not in seen:
                seen.add(finding.fingerprint)
                out.append(finding)
    out.sort(key=lambda f: (SEVERITY_ORDER[f.severity], f.transaction_id))
    return out
