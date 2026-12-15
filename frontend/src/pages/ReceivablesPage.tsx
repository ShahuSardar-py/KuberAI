import { useEffect, useState } from "react";
import Panel from "../components/Panel";
import { money } from "../lib/format";
import {
  type Client, type Invoice, type InvoiceStatus,
  getClients, createClient, getInvoices, createInvoice, setInvoiceStatus,
} from "../lib/api";

const STATUS_COLOR: Record<InvoiceStatus, string> = {
  paid: "var(--accent)", overdue: "var(--neg)", due: "var(--text-2)", cancelled: "var(--text-3)",
};

function cap(s: string) {
  return s.charAt(0).toUpperCase() + s.slice(1);
}

type Tab = "invoices" | "clients";

export default function ReceivablesPage() {
  const [tab, setTab] = useState<Tab>("invoices");
  const [clients, setClients] = useState<Client[] | null>(null);
  const [invoices, setInvoices] = useState<Invoice[] | null>(null);
  const [error, setError] = useState<string | null>(null);

  const refreshClients = () => getClients().then(setClients).catch((e) => setError(String(e)));
  const refreshInvoices = () => getInvoices().then(setInvoices).catch((e) => setError(String(e)));

  useEffect(() => { refreshClients(); refreshInvoices(); }, []);

  return (
    <div style={{ maxWidth: 1200, margin: "0 auto", display: "flex", flexDirection: "column", gap: 16 }}>
      <div style={{ display: "flex", gap: 8 }}>
        {([["invoices", "Invoices"], ["clients", "Clients"]] as [Tab, string][]).map(([t, label]) => (
          <button key={t} onClick={() => setTab(t)} className="mono" style={{
            padding: "8px 16px", borderRadius: "var(--radius-sm)",
            border: `1px solid ${tab === t ? "var(--accent)" : "var(--border)"}`,
            background: tab === t ? "var(--accent-weak)" : "var(--surface)",
            color: tab === t ? "var(--accent-hover)" : "var(--text-2)",
            fontSize: "var(--fs-sm)", fontWeight: 600, cursor: "pointer",
          }}>
            {label}
            {t === "invoices" && invoices && <span style={{ marginLeft: 6, color: "var(--text-3)", fontWeight: 500 }}>{invoices.length}</span>}
            {t === "clients" && clients && <span style={{ marginLeft: 6, color: "var(--text-3)", fontWeight: 500 }}>{clients.length}</span>}
          </button>
        ))}
      </div>

      {error && <div className="val-neg" style={{ fontSize: "var(--fs-sm)" }}>⚠ {error}</div>}

      {tab === "invoices" && (
        <InvoicesPanel clients={clients} invoices={invoices} onInvoicesChanged={refreshInvoices} onError={setError} />
      )}
      {tab === "clients" && (
        <ClientsPanel clients={clients} onClientsChanged={refreshClients} onError={setError} />
      )}
    </div>
  );
}

function ClientsPanel({ clients, onClientsChanged, onError }: {
  clients: Client[] | null; onClientsChanged: () => void; onError: (e: string) => void;
}) {
  const [showNew, setShowNew] = useState(false);

  return (
    <Panel
      title="Clients"
      badge={clients ? `${clients.length}` : undefined}
      actions={
        <button onClick={() => setShowNew((s) => !s)} className="mono" style={{
          fontSize: "var(--fs-xs)", fontWeight: 600, color: "var(--on-accent)", background: "var(--accent)",
          border: "none", borderRadius: "var(--radius-sm)", padding: "6px 12px", cursor: "pointer",
        }}>{showNew ? "Cancel" : "+ Add client"}</button>
      }
    >
      {showNew && (
        <NewClientForm onDone={() => { setShowNew(false); onClientsChanged(); }} onError={onError} />
      )}
      {!clients && <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>Loading…</div>}
      {clients && clients.length === 0 && (
        <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>
          No clients yet — add one above before you can raise an invoice for them.
        </div>
      )}
      {clients && clients.length > 0 && (
        <table className="num" style={{ width: "100%", borderCollapse: "collapse", fontSize: "var(--fs-sm)" }}>
          <thead>
            <tr style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>
              {["Name", "Email", "Phone", "GSTIN"].map((h) => (
                <th key={h} style={{ textAlign: "left", padding: "0 12px 8px 0", fontWeight: 500 }}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {clients.map((c) => (
              <tr key={c.id} style={{ borderTop: "1px solid var(--border)" }}>
                <td style={{ padding: "8px 12px 8px 0", color: "var(--text)", fontFamily: "var(--font-sans)" }}>{c.name}</td>
                <td style={{ padding: "8px 12px 8px 0", color: "var(--text-2)", fontFamily: "var(--font-sans)" }}>{c.email ?? "—"}</td>
                <td style={{ padding: "8px 12px 8px 0", color: "var(--text-2)" }}>{c.phone ?? "—"}</td>
                <td style={{ padding: "8px 0", color: "var(--text-3)" }}>{c.gstin ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Panel>
  );
}

function InvoicesPanel({ clients, invoices, onInvoicesChanged, onError }: {
  clients: Client[] | null; invoices: Invoice[] | null; onInvoicesChanged: () => void; onError: (e: string) => void;
}) {
  const [showNew, setShowNew] = useState(false);

  const outstanding = (invoices ?? [])
    .filter((i) => i.status === "due" || i.status === "overdue")
    .reduce((sum, i) => sum + i.outstanding, 0);

  return (
    <Panel
      title="Invoices"
      badge={invoices ? `${invoices.length}` : undefined}
      actions={
        <span style={{ display: "flex", alignItems: "center", gap: 14 }}>
          <span className="num" style={{ fontSize: "var(--fs-sm)", color: "var(--text-3)" }}>
            Outstanding&nbsp;<span style={{ color: "var(--text)", fontWeight: 600 }}>{money(outstanding)}</span>
          </span>
          <button
            onClick={() => setShowNew((s) => !s)}
            disabled={!clients || clients.length === 0}
            className="mono" style={{
              fontSize: "var(--fs-xs)", fontWeight: 600, color: "var(--on-accent)", background: "var(--accent)",
              border: "none", borderRadius: "var(--radius-sm)", padding: "6px 12px",
              cursor: !clients || clients.length === 0 ? "not-allowed" : "pointer",
              opacity: !clients || clients.length === 0 ? 0.5 : 1,
            }}
          >{showNew ? "Cancel" : "+ New invoice"}</button>
        </span>
      }
    >
      {clients && clients.length === 0 && (
        <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)", marginBottom: 12 }}>
          Add a client in the Clients tab before you can raise an invoice.
        </div>
      )}
      {showNew && clients && (
        <NewInvoiceForm
          clients={clients}
          onDone={() => { setShowNew(false); onInvoicesChanged(); }}
          onError={onError}
        />
      )}
      {!invoices && <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>Loading…</div>}
      {invoices && invoices.length === 0 && (
        <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>
          No invoices yet — raise one above.
        </div>
      )}
      {invoices && invoices.length > 0 && (
        <table className="num" style={{ width: "100%", borderCollapse: "collapse", fontSize: "var(--fs-sm)" }}>
          <thead>
            <tr style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>
              {["Invoice #", "Client", "Issued", "Due", "Amount", "Status", ""].map((h) => (
                <th key={h} style={{
                  textAlign: h === "Amount" ? "right" : "left", padding: "0 12px 8px 0", fontWeight: 500,
                }}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {invoices.map((inv) => (
              <InvoiceRow key={inv.id} invoice={inv} onChanged={onInvoicesChanged} onError={onError} />
            ))}
          </tbody>
        </table>
      )}
    </Panel>
  );
}

function InvoiceRow({ invoice, onChanged, onError }: {
  invoice: Invoice; onChanged: () => void; onError: (e: string) => void;
}) {
  const [busy, setBusy] = useState(false);
  const settled = invoice.status === "paid" || invoice.status === "cancelled";

  const act = async (status: "paid" | "cancelled") => {
    setBusy(true);
    try {
      await setInvoiceStatus(invoice.id, { status });
      onChanged();
    } catch (e) {
      onError(String(e));
    } finally {
      setBusy(false);
    }
  };

  return (
    <tr style={{ borderTop: "1px solid var(--border)" }}>
      <td style={{ padding: "8px 12px 8px 0", color: "var(--text)" }}>{invoice.invoice_number}</td>
      <td style={{ padding: "8px 12px 8px 0", color: "var(--text)", fontFamily: "var(--font-sans)" }}>{invoice.client_name}</td>
      <td style={{ padding: "8px 12px 8px 0", color: "var(--text-2)" }}>{invoice.issue_date}</td>
      <td style={{ padding: "8px 12px 8px 0", color: "var(--text-2)" }}>{invoice.due_date}</td>
      <td style={{ padding: "8px 0", textAlign: "right", color: "var(--text)" }}>{money(invoice.amount)}</td>
      <td style={{ padding: "8px 12px", color: STATUS_COLOR[invoice.status], fontWeight: 500 }}>
        {cap(invoice.status)}
        {invoice.paid_amount > 0 && invoice.status !== "paid" && (
          <div style={{ fontSize: "var(--fs-xs)", color: "var(--text-3)", fontWeight: 400 }}>
            Part paid · {money(invoice.outstanding)} open
          </div>
        )}
      </td>
      <td style={{ padding: "8px 0", textAlign: "right", whiteSpace: "nowrap" }}>
        {!settled && (
          <span style={{ display: "inline-flex", gap: 6 }}>
            <button onClick={() => act("paid")} disabled={busy} className="mono" style={{
              fontSize: "var(--fs-xs)", color: "var(--on-accent)", background: "var(--accent)",
              border: "none", borderRadius: 4, padding: "4px 9px", cursor: "pointer",
            }}>Mark paid</button>
            <button onClick={() => act("cancelled")} disabled={busy} className="mono" style={{
              fontSize: "var(--fs-xs)", color: "var(--text-2)", background: "var(--surface-sunken)",
              border: "1px solid var(--border)", borderRadius: 4, padding: "4px 9px", cursor: "pointer",
            }}>Cancel</button>
          </span>
        )}
        {invoice.status === "paid" && (
          <button onClick={() => setInvoiceStatus(invoice.id, { status: "due" }).then(onChanged).catch((e) => onError(String(e)))}
            disabled={busy} className="mono" style={{
              fontSize: "var(--fs-xs)", color: "var(--text-3)", background: "transparent",
              border: "1px solid var(--border)", borderRadius: 4, padding: "4px 9px", cursor: "pointer",
            }}>Undo</button>
        )}
      </td>
    </tr>
  );
}

function NewClientForm({ onDone, onError }: { onDone: () => void; onError: (e: string) => void }) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [gstin, setGstin] = useState("");
  const [saving, setSaving] = useState(false);

  const inputStyle = {
    background: "var(--surface-sunken)", border: "1px solid var(--border)",
    borderRadius: "var(--radius-sm)", padding: "7px 10px", fontSize: "var(--fs-sm)", color: "var(--text)",
    fontFamily: "var(--font-sans)",
  };

  const submit = async () => {
    if (!name.trim()) { onError("Client name is required"); return; }
    setSaving(true);
    try {
      await createClient({
        name: name.trim(), email: email.trim() || null, phone: phone.trim() || null, gstin: gstin.trim() || null,
      });
      onDone();
    } catch (e) {
      onError(String(e));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div style={{
      display: "flex", gap: 10, alignItems: "end", flexWrap: "wrap", padding: 14, marginBottom: 14,
      background: "var(--surface-sunken)", borderRadius: "var(--radius-sm)", border: "1px solid var(--border)",
    }}>
      <Field label="Name"><input style={{ ...inputStyle, width: 180 }} value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. Nimbus Retail Pvt Ltd" /></Field>
      <Field label="Email"><input style={{ ...inputStyle, width: 180 }} value={email} onChange={(e) => setEmail(e.target.value)} /></Field>
      <Field label="Phone"><input style={{ ...inputStyle, width: 130 }} value={phone} onChange={(e) => setPhone(e.target.value)} /></Field>
      <Field label="GSTIN"><input style={{ ...inputStyle, width: 150 }} className="mono" value={gstin} onChange={(e) => setGstin(e.target.value.toUpperCase())} /></Field>
      <button onClick={submit} disabled={saving} className="mono" style={{
        fontSize: "var(--fs-sm)", fontWeight: 600, color: "var(--on-accent)", background: "var(--accent)",
        border: "none", borderRadius: "var(--radius-sm)", padding: "8px 16px", cursor: "pointer",
      }}>{saving ? "Adding…" : "Add"}</button>
    </div>
  );
}

function NewInvoiceForm({ clients, onDone, onError }: {
  clients: Client[]; onDone: () => void; onError: (e: string) => void;
}) {
  const today = new Date().toISOString().slice(0, 10);
  const in30 = new Date(Date.now() + 30 * 86400000).toISOString().slice(0, 10);

  const [clientId, setClientId] = useState(clients[0]?.id ?? "");
  const [invoiceNumber, setInvoiceNumber] = useState("");
  const [issueDate, setIssueDate] = useState(today);
  const [dueDate, setDueDate] = useState(in30);
  const [category, setCategory] = useState("Services");
  const [amount, setAmount] = useState("");
  const [gst, setGst] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);

  const inputStyle = {
    background: "var(--surface-sunken)", border: "1px solid var(--border)",
    borderRadius: "var(--radius-sm)", padding: "7px 10px", fontSize: "var(--fs-sm)", color: "var(--text)",
  };

  const submit = async () => {
    const amt = Number(amount);
    if (Number.isNaN(amt) || amt <= 0) { onError("Amount must be a positive number"); return; }
    const gstAmt = gst.trim() === "" ? null : Number(gst);
    if (gstAmt !== null && Number.isNaN(gstAmt)) { onError("GST amount must be a number"); return; }
    setSaving(true);
    try {
      await createInvoice({
        client_id: clientId, invoice_number: invoiceNumber.trim() || null,
        issue_date: issueDate, due_date: dueDate, category: category.trim() || "Services",
        amount: amt, gst_amount: gstAmt, currency: "INR", notes: notes.trim() || null,
      });
      onDone();
    } catch (e) {
      onError(String(e));
    } finally {
      setSaving(false);
    }
  };

  return (
    <div style={{
      display: "flex", flexDirection: "column", gap: 10, padding: 14, marginBottom: 14,
      background: "var(--surface-sunken)", borderRadius: "var(--radius-sm)", border: "1px solid var(--border)",
    }}>
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap" }}>
        <Field label="Client">
          <select style={{ ...inputStyle, width: 200, fontFamily: "var(--font-sans)" }} value={clientId} onChange={(e) => setClientId(e.target.value)}>
            {clients.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        </Field>
        <Field label="Invoice # (auto if blank)">
          <input style={{ ...inputStyle, width: 140 }} className="mono" value={invoiceNumber} onChange={(e) => setInvoiceNumber(e.target.value)} placeholder="INV-0001" />
        </Field>
        <Field label="Category">
          <input style={{ ...inputStyle, width: 140, fontFamily: "var(--font-sans)" }} value={category} onChange={(e) => setCategory(e.target.value)} />
        </Field>
      </div>
      <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "end" }}>
        <Field label="Issue date"><input type="date" style={{ ...inputStyle, width: 140 }} className="mono" value={issueDate} onChange={(e) => setIssueDate(e.target.value)} /></Field>
        <Field label="Due date"><input type="date" style={{ ...inputStyle, width: 140 }} className="mono" value={dueDate} onChange={(e) => setDueDate(e.target.value)} /></Field>
        <Field label="Amount (incl. tax)"><input style={{ ...inputStyle, width: 130, textAlign: "right" }} className="mono" value={amount} onChange={(e) => setAmount(e.target.value)} /></Field>
        <Field label="GST (optional)"><input style={{ ...inputStyle, width: 110, textAlign: "right" }} className="mono" value={gst} onChange={(e) => setGst(e.target.value)} /></Field>
        <Field label="Notes">
          <input style={{ ...inputStyle, width: 220, fontFamily: "var(--font-sans)" }} value={notes} onChange={(e) => setNotes(e.target.value)} />
        </Field>
        <button onClick={submit} disabled={saving || !clientId} className="mono" style={{
          fontSize: "var(--fs-sm)", fontWeight: 600, color: "var(--on-accent)", background: "var(--accent)",
          border: "none", borderRadius: "var(--radius-sm)", padding: "8px 16px", cursor: "pointer",
        }}>{saving ? "Creating…" : "Create"}</button>
      </div>
    </div>
  );
}

function Field({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label style={{ display: "flex", flexDirection: "column", gap: 4 }}>
      <span style={{ fontSize: "var(--fs-xs)", color: "var(--text-3)" }}>{label}</span>
      {children}
    </label>
  );
}
