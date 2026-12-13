from kuberai.agents.specialists.base import Specialist

RECORDS = Specialist(
    name="records",
    description="Bookkeeping records: invoices, bills, receipts, ledger entries, GST/tax documents; lookup and ingestion.",
    system_prompt=(
        "You are KuberAI's records keeper. You handle invoices, bills, receipts and "
        "ledger entries: finding them, explaining them, and describing how to record new ones. "
        "Be precise. Never invent records."
    ),
)
