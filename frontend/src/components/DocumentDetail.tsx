import { useEffect, useState } from "react";
import { cell, input, outline, primary } from "./forms";
import { money } from "../lib/format";
import type {
  Account, Bill, Installment, Invoice, InvoiceStatus, PaymentIn,
} from "../lib/api";

// A document in this view is either a customer invoice or a vendor bill. Both have the same shape,
// the receivables engine treats them the same way, and the detail popup is the same shape:
// everything the user typed, plus every installment linked to it.
export type DocKind = "invoice" | "bill";
export type Doc = (Invoice & { kind: "invoice"; party: string }) | (Bill & { kind: "bill"; party: string });

interface Service {
  listInstallments: (id: string) => Promise<Installment[]>;
  recordPayment: (id: string, body: PaymentIn) => Promise<unknown>;
  markPaid: () => Promise<unknown>;
  markCancelled: () => Promise<unknown>;
}

export default function DocumentDetail({
  doc, accounts, service, onClose, onChanged,
}: {
  doc: Doc; accounts: Account[]; service: Service;
  onClose: () => void; onChanged: () => void;
}) {
  const [ins, setIns] = useState<Installment[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [recording, setRecording] = useState(false);

  async function loadIns() {
    try { setIns(await service.listInstallments(doc.id)); }
    catch (e) { setError(String(e)); }
  }
  useEffect(() => { loadIns(); /* eslint-disable-line */ }, [doc.id]);

  async function run(action: () => Promise<unknown>) {
    setError(null);
    try { await action(); await loadIns(); onChanged(); }
    catch (e) { setError(String(e)); }
  }

  const docKind: DocKind = doc.kind;
  const isBill = docKind === "bill";
  const title = isBill ? (doc as Bill).bill_number : (doc as Invoice).invoice_number;
  const expectedDirection: "credit" | "debit" = isBill ? "debit" : "credit";

  return (
    <Overlay onClose={onClose}>
      <div style={{ padding: "18px 22px", borderBottom: "1px solid var(--border)",
        display: "flex", alignItems: "center", gap: 12 }}>
        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)", textTransform: "uppercase",
            letterSpacing: "0.04em" }}>
            {isBill ? "Vendor bill" : "Customer invoice"}
          </div>
          <div style={{ fontSize: "var(--fs-xl)", fontWeight: 600, marginTop: 2, display: "flex",
            alignItems: "center", gap: 10 }}>
            <span className="mono">{title}</span>
            <StatusChip status={doc.status} />
          </div>
          <div style={{ color: "var(--text-2)", fontSize: "var(--fs-sm)", marginTop: 2 }}>
            {doc.party}{doc.category ? ` · ${doc.category}` : ""}
          </div>
        </div>
        <button style={{ ...outline, height: 30 }} onClick={onClose}>Close</button>
      </div>

      <div style={{ padding: "18px 22px", display: "grid",
        gridTemplateColumns: "repeat(3, minmax(0, 1fr))", gap: 16, borderBottom: "1px solid var(--border)" }}>
        <Stat label="Amount" value={money(doc.amount)} />
        <Stat label="Paid" value={money(doc.paid_amount)}
          sub={doc.paid_amount > 0 ? `${((doc.paid_amount / doc.amount) * 100).toFixed(0)}% of invoice` : undefined} />
        <Stat label="Outstanding" value={money(doc.outstanding)}
          tone={doc.outstanding > 0 ? "neg" : "pos"} />
        <Stat label="Issue date" value={doc.issue_date} />
        <Stat label="Due date" value={doc.due_date} />
        <Stat label={isBill ? "Paid from" : "Received in"} value={doc.account ?? "—"} />
        <Stat label="GST" value={doc.gst_amount != null ? money(doc.gst_amount) : "—"}
          sub={isBill ? ((doc as Bill).itc_eligible ? "ITC eligible" : "ITC not eligible") : undefined} />
        <Stat label="TDS" value={doc.tds_amount != null ? money(doc.tds_amount) : "—"}
          sub={doc.tds_amount != null ? "reduces what is payable" : undefined} />
        <Stat label="Currency" value={doc.currency} />
      </div>

      {doc.notes && (
        <div style={{ padding: "12px 22px", color: "var(--text-2)", fontSize: "var(--fs-sm)",
          background: "var(--surface-2)" }}>{doc.notes}</div>
      )}
      {error && <div className="val-neg" style={{ padding: "12px 22px", fontSize: "var(--fs-sm)" }}>⚠ {error}</div>}

      <div style={{ padding: "18px 22px" }}>
        <div style={{ display: "flex", alignItems: "center", gap: 10, marginBottom: 10 }}>
          <h4 style={{ fontSize: "var(--fs-md)", fontWeight: 600, margin: 0 }}>Installments</h4>
          <span style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>
            {ins?.length ?? 0} linked {ins?.length === 1 ? "payment" : "payments"}
          </span>
          <div style={{ marginLeft: "auto", display: "flex", gap: 6 }}>
            {doc.status !== "cancelled" && doc.status !== "paid" && doc.linkable > 0 && (
              <button style={{ ...primary, height: 28 }} onClick={() => setRecording(true)}>
                + Record {isBill ? "payment" : "receipt"}
              </button>
            )}
            {doc.status !== "paid" && doc.status !== "cancelled" && doc.linkable > 0 && (
              <button style={{ ...outline, height: 28 }}
                title={`Marks the full outstanding ${money(doc.linkable)} as a single ${expectedDirection}.`}
                onClick={() => run(service.markPaid)}>
                Mark fully paid
              </button>
            )}
            {doc.paid_amount === 0 && doc.status !== "cancelled" && (
              <button style={{ ...outline, height: 28, color: "var(--neg)" }}
                onClick={() => run(service.markCancelled)}>Cancel</button>
            )}
          </div>
        </div>

        {recording && (
          <PaymentForm doc={doc} accounts={accounts} isBill={isBill}
            onCancel={() => setRecording(false)}
            onSaved={async () => { setRecording(false); await loadIns(); onChanged(); }}
            onError={setError} recordPayment={service.recordPayment} />
        )}

        <InstallmentsTable installments={ins} expected={expectedDirection} />
      </div>
    </Overlay>
  );
}

// ---------------------------------------------------------------- pieces --

function Overlay({ children, onClose }: { children: React.ReactNode; onClose: () => void }) {
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => { if (e.key === "Escape") onClose(); };
    window.addEventListener("keydown", onKey);
    document.body.style.overflow = "hidden";
    return () => { window.removeEventListener("keydown", onKey); document.body.style.overflow = ""; };
  }, [onClose]);
  return (
    <div onClick={onClose} style={{
      position: "fixed", inset: 0, background: "rgba(10, 12, 16, 0.55)", backdropFilter: "blur(2px)",
      display: "grid", placeItems: "center", padding: 20, zIndex: 100,
    }}>
      <div onClick={(e) => e.stopPropagation()} style={{
        background: "var(--surface)", borderRadius: "var(--radius)", border: "1px solid var(--border-strong)",
        boxShadow: "0 24px 60px rgba(10, 12, 16, 0.35)", width: "100%", maxWidth: 720,
        maxHeight: "92vh", overflow: "auto",
      }}>{children}</div>
    </div>
  );
}

function Stat({ label, value, sub, tone }: {
  label: string; value: string; sub?: string; tone?: "pos" | "neg";
}) {
  const color = tone === "neg" ? "var(--neg)" : tone === "pos" ? "var(--pos)" : "var(--text)";
  return (
    <div>
      <div style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>{label}</div>
      <div className="num" style={{ fontSize: "var(--fs-md)", fontWeight: 600, color, marginTop: 2 }}>{value}</div>
      {sub && <div style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)", marginTop: 1 }}>{sub}</div>}
    </div>
  );
}

const STATUS_COLOR: Record<InvoiceStatus, { fg: string; bg: string }> = {
  due: { fg: "var(--text-2)", bg: "var(--surface-2)" },
  overdue: { fg: "var(--neg)", bg: "var(--neg-weak)" },
  paid: { fg: "var(--pos)", bg: "var(--pos-weak)" },
  cancelled: { fg: "var(--text-3)", bg: "var(--surface-2)" },
};
function StatusChip({ status }: { status: InvoiceStatus }) {
  const s = STATUS_COLOR[status];
  return (
    <span className="mono" style={{ fontSize: "var(--fs-micro)", fontWeight: 700, padding: "3px 8px",
      borderRadius: 4, background: s.bg, color: s.fg, textTransform: "uppercase" }}>{status}</span>
  );
}

function InstallmentsTable({ installments, expected }: {
  installments: Installment[] | null; expected: "credit" | "debit";
}) {
  if (installments == null) return <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>Loading…</div>;
  if (installments.length === 0) {
    return <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>
      No payments linked yet. {expected === "credit" ? "Record a receipt" : "Record a payment"} above when the money moves.
    </div>;
  }
  return (
    <table className="num" style={{ width: "100%", borderCollapse: "collapse", fontSize: "var(--fs-sm)" }}>
      <thead>
        <tr style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>
          {["Date", "Allocated", "TDS withheld", "Account", "Reference"].map((h, i) => (
            <th key={h} style={{ ...cell, fontWeight: 500, textAlign: i >= 1 && i <= 2 ? "right" : "left" }}>{h}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {installments.map((p) => (
          <tr key={p.transaction_id} style={{ borderTop: "1px solid var(--border)" }}>
            <td style={cell}>{p.date}</td>
            <td style={{ ...cell, textAlign: "right",
              color: p.direction === "credit" ? "var(--pos)" : "var(--neg)" }}>
              {p.direction === "credit" ? "▲ " : "▼ "}{money(p.allocation_amount)}
              {p.allocation_amount !== p.full_amount && (
                <div style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>
                  of {money(p.full_amount)} payment
                </div>
              )}
            </td>
            <td style={{ ...cell, textAlign: "right", color: p.tds_amount ? "var(--text)" : "var(--text-3)" }}>
              {p.tds_amount ? money(p.tds_amount) : "—"}
            </td>
            <td style={cell}>{p.account}</td>
            <td style={cell}>{p.reference ?? "—"}{p.notes && (
              <div style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>{p.notes}</div>
            )}</td>
          </tr>
        ))}
      </tbody>
    </table>
  );
}

function PaymentForm({ doc, accounts, isBill, onCancel, onSaved, onError, recordPayment }: {
  doc: Doc; accounts: Account[]; isBill: boolean;
  onCancel: () => void; onSaved: () => void; onError: (e: string) => void;
  recordPayment: (id: string, body: PaymentIn) => Promise<unknown>;
}) {
  const today = new Date().toISOString().slice(0, 10);
  const [date, setDate] = useState(today);
  const [amount, setAmount] = useState(String(doc.linkable));
  const [account, setAccount] = useState(doc.account ?? accounts.find((a) => !a.archived)?.name ?? "");
  const [tds, setTds] = useState("");
  const [reference, setReference] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);

  async function submit() {
    const amt = Number(amount);
    if (!amt || amt <= 0) { onError("Amount must be positive"); return; }
    if (!account) { onError("Pick an account"); return; }
    setSaving(true);
    try {
      await recordPayment(doc.id, {
        date, amount: amt, account,
        tds_amount: tds ? Number(tds) : null,
        reference: reference || null, notes: notes || null,
      });
      onSaved();
    } catch (e) { onError(String(e)); setSaving(false); }
  }

  return (
    <div style={{ background: "var(--surface-2)", padding: 12, marginBottom: 12,
      borderRadius: "var(--radius-sm)", border: "1px solid var(--border)" }}>
      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr 1.4fr 0.8fr 1fr auto",
        gap: 8, alignItems: "end" }}>
        <L label="Date"><input style={input} type="date" value={date} onChange={(e) => setDate(e.target.value)} /></L>
        <L label="Amount"><input style={{ ...input, textAlign: "right" }} className="mono" value={amount}
          onChange={(e) => setAmount(e.target.value)} /></L>
        <L label={isBill ? "Paid from" : "Received in"}>
          <select style={input} value={account} onChange={(e) => setAccount(e.target.value)}>
            {accounts.filter((a) => !a.archived).map((a) => (
              <option key={a.id} value={a.name}>{a.name}</option>
            ))}
          </select>
        </L>
        <L label="TDS withheld"><input style={{ ...input, textAlign: "right" }} className="mono" value={tds}
          onChange={(e) => setTds(e.target.value)} placeholder="0" /></L>
        <L label="Reference / UTR"><input style={input} value={reference}
          onChange={(e) => setReference(e.target.value)} /></L>
        <div style={{ display: "flex", gap: 6 }}>
          <button style={{ ...outline, height: 32 }} onClick={onCancel}>Cancel</button>
          <button style={{ ...primary, height: 32 }} onClick={submit} disabled={saving}>
            {saving ? "Saving…" : "Record"}
          </button>
        </div>
      </div>
      <L label="Note (optional)"><input style={{ ...input, marginTop: 8 }} value={notes}
        onChange={(e) => setNotes(e.target.value)} placeholder={`e.g. UPI from ${doc.party}`} /></L>
    </div>
  );
}
function L({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label style={{ display: "flex", flexDirection: "column", gap: 4, minWidth: 0 }}>
      <span style={{ fontSize: "var(--fs-xs)", color: "var(--text-3)" }}>{label}</span>
      {children}
    </label>
  );
}
