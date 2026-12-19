import { useEffect, useState } from "react";
import Panel from "../components/Panel";
import DocumentDetail, { type Doc } from "../components/DocumentDetail";
import { cell, input, outline, primary } from "../components/forms";
import { money } from "../lib/format";
import {
  createBill, createClient, createInvoice, getAccounts, getBills, getBillInstallments, getClients,
  getInvoiceInstallments, getInvoices, recordBillPayment, recordInvoicePayment, setBillStatus,
  setInvoiceStatus,
  type Account, type Bill, type Client, type Invoice, type InvoiceStatus,
} from "../lib/api";

type Tab = "receivables" | "payables" | "clients";
const TABS: [Tab, string][] = [
  ["receivables", "Receivables"], ["payables", "Payables"], ["clients", "Clients"],
];
const STATUS_COLOR: Record<InvoiceStatus, { fg: string; bg: string }> = {
  due: { fg: "var(--text-2)", bg: "var(--surface-2)" },
  overdue: { fg: "var(--neg)", bg: "var(--neg-weak)" },
  paid: { fg: "var(--pos)", bg: "var(--pos-weak)" },
  cancelled: { fg: "var(--text-3)", bg: "var(--surface-2)" },
};

export default function ReceivablesPage() {
  const [tab, setTab] = useState<Tab>("receivables");
  const [clients, setClients] = useState<Client[] | null>(null);
  const [invoices, setInvoices] = useState<Invoice[] | null>(null);
  const [bills, setBills] = useState<Bill[] | null>(null);
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [openDoc, setOpenDoc] = useState<Doc | null>(null);

  const refreshClients = () => getClients().then(setClients).catch((e) => setError(String(e)));
  const refreshInvoices = () => getInvoices().then(setInvoices).catch((e) => setError(String(e)));
  const refreshBills = () => getBills().then(setBills).catch((e) => setError(String(e)));
  const refreshAccounts = () => getAccounts().then(setAccounts).catch(() => {});

  useEffect(() => { refreshClients(); refreshInvoices(); refreshBills(); refreshAccounts(); }, []);

  // Keep the modal's doc fresh when the underlying list changes (e.g. after a payment).
  useEffect(() => {
    if (!openDoc) return;
    const latest = openDoc.kind === "invoice"
      ? invoices?.find((i) => i.id === openDoc.id)
      : bills?.find((b) => b.id === openDoc.id);
    if (!latest) { setOpenDoc(null); return; }
    const latestParty = openDoc.kind === "invoice"
      ? (latest as Invoice).client_name : (latest as Bill).party_name;
    if (JSON.stringify({ ...latest }) !== JSON.stringify({ ...openDoc, party: undefined, kind: undefined })) {
      setOpenDoc({ ...(latest as Invoice & Bill), party: latestParty, kind: openDoc.kind } as Doc);
    }
  }, [invoices, bills]); // eslint-disable-line

  function open(doc: Invoice | Bill, kind: "invoice" | "bill") {
    const party = kind === "invoice" ? (doc as Invoice).client_name : (doc as Bill).party_name;
    setOpenDoc({ ...(doc as Invoice & Bill), party, kind } as Doc);
  }

  return (
    <div style={{ maxWidth: 1200, margin: "0 auto", display: "flex", flexDirection: "column", gap: 16 }}>
      <div style={{ display: "flex", gap: 8 }}>
        {TABS.map(([t, label]) => (
          <button key={t} onClick={() => setTab(t)} className="mono" style={{
            padding: "8px 16px", borderRadius: "var(--radius-sm)",
            border: `1px solid ${tab === t ? "var(--accent)" : "var(--border)"}`,
            background: tab === t ? "var(--accent-weak)" : "var(--surface)",
            color: tab === t ? "var(--accent-hover)" : "var(--text-2)",
            fontSize: "var(--fs-sm)", fontWeight: 600, cursor: "pointer",
          }}>
            {label}
            <TabCount t={t} invoices={invoices} bills={bills} clients={clients} />
          </button>
        ))}
      </div>

      {error && <div className="val-neg" style={{ fontSize: "var(--fs-sm)" }}>⚠ {error}</div>}

      {tab === "receivables" && (
        <InvoicesPanel clients={clients} invoices={invoices} onInvoicesChanged={refreshInvoices}
          onError={setError} onOpen={(i) => open(i, "invoice")} />
      )}
      {tab === "payables" && (
        <BillsPanel vendors={clients} bills={bills} onBillsChanged={refreshBills}
          onError={setError} onOpen={(b) => open(b, "bill")} />
      )}
      {tab === "clients" && (
        <ClientsPanel clients={clients} onClientsChanged={refreshClients} onError={setError} />
      )}

      {openDoc && (
        <DocumentDetail doc={openDoc} accounts={accounts}
          service={openDoc.kind === "invoice" ? {
            listInstallments: getInvoiceInstallments,
            recordPayment: recordInvoicePayment,
            markPaid: () => setInvoiceStatus(openDoc.id, { status: "paid" }).then(refreshInvoices),
            markCancelled: () => setInvoiceStatus(openDoc.id, { status: "cancelled" }).then(refreshInvoices),
          } : {
            listInstallments: getBillInstallments,
            recordPayment: recordBillPayment,
            markPaid: () => setBillStatus(openDoc.id, { status: "paid" }).then(refreshBills),
            markCancelled: () => setBillStatus(openDoc.id, { status: "cancelled" }).then(refreshBills),
          }}
          onClose={() => setOpenDoc(null)}
          onChanged={() => { refreshInvoices(); refreshBills(); refreshAccounts(); }} />
      )}
    </div>
  );
}

function TabCount({ t, invoices, bills, clients }: {
  t: Tab; invoices: Invoice[] | null; bills: Bill[] | null; clients: Client[] | null;
}) {
  const n = t === "receivables" ? invoices?.length : t === "payables" ? bills?.length : clients?.length;
  if (n == null) return null;
  return <span style={{ marginLeft: 6, color: "var(--text-3)", fontWeight: 500 }}>{n}</span>;
}

// ------------------------------------------------------------- Invoices --

function InvoicesPanel({ clients, invoices, onInvoicesChanged, onError, onOpen }: {
  clients: Client[] | null; invoices: Invoice[] | null;
  onInvoicesChanged: () => void; onError: (e: string) => void; onOpen: (inv: Invoice) => void;
}) {
  const [showNew, setShowNew] = useState(false);
  const outstanding = (invoices ?? [])
    .filter((i) => i.status === "due" || i.status === "overdue")
    .reduce((sum, i) => sum + i.outstanding, 0);

  return (
    <Panel title="Receivables" badge={invoices ? `${invoices.length}` : undefined}
      actions={
        <span style={{ display: "flex", alignItems: "center", gap: 14 }}>
          <span className="num" style={{ fontSize: "var(--fs-sm)", color: "var(--text-3)" }}>
            Outstanding&nbsp;<span style={{ color: "var(--text)", fontWeight: 600 }}>{money(outstanding)}</span>
          </span>
          <button onClick={() => setShowNew((s) => !s)} disabled={!clients || clients.length === 0}
            style={{ ...primary, height: 30, opacity: (!clients || clients.length === 0) ? 0.5 : 1 }}>
            {showNew ? "Cancel" : "+ New invoice"}
          </button>
        </span>
      }>
      {clients && clients.length === 0 && (
        <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)", marginBottom: 12 }}>
          Add a client in the Clients tab before you can raise an invoice.
        </div>
      )}
      {showNew && clients && (
        <NewInvoiceForm clients={clients}
          onDone={() => { setShowNew(false); onInvoicesChanged(); }} onError={onError} />
      )}
      {!invoices && <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>Loading…</div>}
      {invoices && invoices.length === 0 && (
        <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>No invoices yet — raise one above.</div>
      )}
      {invoices && invoices.length > 0 && (
        <DocTable
          rows={invoices.map((i) => ({
            id: i.id, number: i.invoice_number, party: i.client_name,
            issue_date: i.issue_date, due_date: i.due_date, amount: i.amount,
            status: i.status, paid_amount: i.paid_amount, outstanding: i.outstanding,
            onClick: () => onOpen(i),
          }))}
          numberLabel="Invoice #" />
      )}
    </Panel>
  );
}

// ---------------------------------------------------------------- Bills --

function BillsPanel({ vendors, bills, onBillsChanged, onError, onOpen }: {
  vendors: Client[] | null; bills: Bill[] | null;
  onBillsChanged: () => void; onError: (e: string) => void; onOpen: (b: Bill) => void;
}) {
  const [showNew, setShowNew] = useState(false);
  const outstanding = (bills ?? [])
    .filter((b) => b.status === "due" || b.status === "overdue")
    .reduce((sum, b) => sum + b.outstanding, 0);

  return (
    <Panel title="Payables" badge={bills ? `${bills.length}` : undefined}
      actions={
        <span style={{ display: "flex", alignItems: "center", gap: 14 }}>
          <span className="num" style={{ fontSize: "var(--fs-sm)", color: "var(--text-3)" }}>
            To pay&nbsp;<span style={{ color: "var(--text)", fontWeight: 600 }}>{money(outstanding)}</span>
          </span>
          <button onClick={() => setShowNew((s) => !s)} disabled={!vendors || vendors.length === 0}
            style={{ ...primary, height: 30, opacity: (!vendors || vendors.length === 0) ? 0.5 : 1 }}>
            {showNew ? "Cancel" : "+ New vendor bill"}
          </button>
        </span>
      }>
      <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)", marginBottom: 12 }}>
        A vendor bill is an invoice you received (not raised). Add vendors in the Clients tab, then
        enter their bill number here. GST on an ITC-eligible bill is money you can claim back against
        output GST.
      </div>
      {vendors && vendors.length === 0 && (
        <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)", marginBottom: 12 }}>
          Add a vendor (in Clients) before you can enter a bill.
        </div>
      )}
      {showNew && vendors && (
        <NewBillForm vendors={vendors}
          onDone={() => { setShowNew(false); onBillsChanged(); }} onError={onError} />
      )}
      {!bills && <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>Loading…</div>}
      {bills && bills.length === 0 && (
        <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>No vendor bills yet.</div>
      )}
      {bills && bills.length > 0 && (
        <DocTable
          rows={bills.map((b) => ({
            id: b.id, number: b.bill_number, party: b.party_name,
            issue_date: b.issue_date, due_date: b.due_date, amount: b.amount,
            status: b.status, paid_amount: b.paid_amount, outstanding: b.outstanding,
            onClick: () => onOpen(b),
            extra: !b.itc_eligible ? "ITC not eligible" : undefined,
          }))}
          numberLabel="Bill #" />
      )}
    </Panel>
  );
}

// --------------------------------------------------- Shared docs table --

interface DocRow {
  id: string; number: string; party: string; issue_date: string; due_date: string;
  amount: number; status: InvoiceStatus; paid_amount: number; outstanding: number;
  onClick: () => void; extra?: string;
}

function DocTable({ rows, numberLabel }: { rows: DocRow[]; numberLabel: string }) {
  return (
    <table className="num" style={{ width: "100%", borderCollapse: "collapse", fontSize: "var(--fs-sm)" }}>
      <thead>
        <tr style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>
          {[numberLabel, "Party", "Issued", "Due", "Amount", "Status"].map((h, i) => (
            <th key={h} style={{ ...cell, fontWeight: 500, textAlign: i === 4 ? "right" : "left" }}>{h}</th>
          ))}
        </tr>
      </thead>
      <tbody>
        {rows.map((r) => {
          const s = STATUS_COLOR[r.status];
          return (
            <tr key={r.id} onClick={r.onClick} style={{
              borderTop: "1px solid var(--border)", cursor: "pointer",
            }}
              onMouseEnter={(e) => (e.currentTarget.style.background = "var(--surface-2)")}
              onMouseLeave={(e) => (e.currentTarget.style.background = "")}>
              <td style={{ ...cell, color: "var(--text)", fontFamily: "var(--font-mono)" }}>{r.number}</td>
              <td style={{ ...cell, color: "var(--text)", fontFamily: "var(--font-sans)" }}>
                {r.party}
                {r.extra && <div style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>{r.extra}</div>}
              </td>
              <td style={{ ...cell, color: "var(--text-2)" }}>{r.issue_date}</td>
              <td style={{ ...cell, color: "var(--text-2)" }}>{r.due_date}</td>
              <td style={{ ...cell, textAlign: "right", color: "var(--text)" }}>{money(r.amount)}</td>
              <td style={cell}>
                <span className="mono" style={{ fontSize: "var(--fs-micro)", fontWeight: 700,
                  padding: "2px 7px", borderRadius: 4, background: s.bg, color: s.fg,
                  textTransform: "uppercase" }}>{r.status}</span>
                {r.paid_amount > 0 && r.status !== "paid" && (
                  <div style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)", marginTop: 2 }}>
                    Part paid · {money(r.outstanding)} open
                  </div>
                )}
              </td>
            </tr>
          );
        })}
      </tbody>
    </table>
  );
}

// --------------------------------------------------------- Clients tab --

function ClientsPanel({ clients, onClientsChanged, onError }: {
  clients: Client[] | null; onClientsChanged: () => void; onError: (e: string) => void;
}) {
  const [showAdd, setShowAdd] = useState(false);
  return (
    <Panel title="Clients" badge={clients ? `${clients.length}` : undefined}
      actions={
        <button onClick={() => setShowAdd((s) => !s)} style={{ ...primary, height: 30 }}>
          {showAdd ? "Cancel" : "+ Add client"}
        </button>
      }>
      {showAdd && (
        <NewClientForm onDone={() => { setShowAdd(false); onClientsChanged(); }} onError={onError} />
      )}
      {!clients && <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>Loading…</div>}
      {clients && clients.length === 0 && (
        <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>
          No clients yet. Add one above (clients and vendors live in the same list).
        </div>
      )}
      {clients && clients.length > 0 && (
        <table className="num" style={{ width: "100%", borderCollapse: "collapse", fontSize: "var(--fs-sm)" }}>
          <thead>
            <tr style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>
              {["Name", "Email", "Phone", "GSTIN"].map((h) => (
                <th key={h} style={{ ...cell, fontWeight: 500 }}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {clients.map((c) => (
              <tr key={c.id} style={{ borderTop: "1px solid var(--border)" }}>
                <td style={{ ...cell, color: "var(--text)", fontFamily: "var(--font-sans)" }}>{c.name}</td>
                <td style={{ ...cell, color: "var(--text-2)" }}>{c.email ?? "—"}</td>
                <td style={{ ...cell, color: "var(--text-2)" }}>{c.phone ?? "—"}</td>
                <td style={{ ...cell, color: "var(--text-3)" }}>{c.gstin ?? "—"}</td>
              </tr>
            ))}
          </tbody>
        </table>
      )}
    </Panel>
  );
}

// --------------------------------------------------------------- forms --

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
  const [tds, setTds] = useState("");
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);

  async function submit() {
    const amt = Number(amount);
    if (!amt || amt <= 0) { onError("Amount must be positive"); return; }
    setSaving(true);
    try {
      await createInvoice({
        client_id: clientId, invoice_number: invoiceNumber.trim() || null,
        issue_date: issueDate, due_date: dueDate, category: category.trim() || "Services",
        amount: amt, gst_amount: gst ? Number(gst) : null,
        tds_amount: tds ? Number(tds) : null,
        currency: "INR", notes: notes.trim() || null,
      });
      onDone();
    } catch (e) { onError(String(e)); setSaving(false); }
  }

  return (
    <FormBox>
      <Row>
        <F label="Client">
          <select style={input} value={clientId} onChange={(e) => setClientId(e.target.value)}>
            {clients.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
          </select>
        </F>
        <F label="Invoice # (auto if blank)">
          <input style={input} className="mono" value={invoiceNumber}
            onChange={(e) => setInvoiceNumber(e.target.value)} placeholder="INV-0001" /></F>
        <F label="Category">
          <input style={input} value={category} onChange={(e) => setCategory(e.target.value)} /></F>
      </Row>
      <Row>
        <F label="Issue date"><input type="date" style={input} className="mono" value={issueDate}
          onChange={(e) => setIssueDate(e.target.value)} /></F>
        <F label="Due date"><input type="date" style={input} className="mono" value={dueDate}
          onChange={(e) => setDueDate(e.target.value)} /></F>
        <F label="Amount (incl. tax)"><input style={{ ...input, textAlign: "right" }} className="mono"
          value={amount} onChange={(e) => setAmount(e.target.value)} /></F>
        <F label="GST"><input style={{ ...input, textAlign: "right" }} className="mono" value={gst}
          onChange={(e) => setGst(e.target.value)} placeholder="0" /></F>
        <F label="TDS to withhold"><input style={{ ...input, textAlign: "right" }} className="mono"
          value={tds} onChange={(e) => setTds(e.target.value)} placeholder="0" /></F>
      </Row>
      <Row>
        <F label="Notes"><input style={input} value={notes}
          onChange={(e) => setNotes(e.target.value)} /></F>
        <button onClick={submit} disabled={saving || !clientId}
          style={{ ...primary, height: 32, alignSelf: "end" }}>
          {saving ? "Creating…" : "Create"}
        </button>
      </Row>
    </FormBox>
  );
}

function NewBillForm({ vendors, onDone, onError }: {
  vendors: Client[]; onDone: () => void; onError: (e: string) => void;
}) {
  const today = new Date().toISOString().slice(0, 10);
  const in30 = new Date(Date.now() + 30 * 86400000).toISOString().slice(0, 10);
  const [partyId, setPartyId] = useState(vendors[0]?.id ?? "");
  const [billNumber, setBillNumber] = useState("");
  const [issueDate, setIssueDate] = useState(today);
  const [dueDate, setDueDate] = useState(in30);
  const [category, setCategory] = useState("Services");
  const [amount, setAmount] = useState("");
  const [gst, setGst] = useState("");
  const [tds, setTds] = useState("");
  const [itc, setItc] = useState(true);
  const [notes, setNotes] = useState("");
  const [saving, setSaving] = useState(false);

  async function submit() {
    if (!billNumber.trim()) { onError("Vendor bill number is required"); return; }
    const amt = Number(amount);
    if (!amt || amt <= 0) { onError("Amount must be positive"); return; }
    setSaving(true);
    try {
      await createBill({
        party_id: partyId, bill_number: billNumber.trim(),
        issue_date: issueDate, due_date: dueDate, category: category.trim() || "Services",
        amount: amt, gst_amount: gst ? Number(gst) : null,
        tds_amount: tds ? Number(tds) : null, itc_eligible: itc,
        currency: "INR", notes: notes.trim() || null,
      });
      onDone();
    } catch (e) { onError(String(e)); setSaving(false); }
  }

  return (
    <FormBox>
      <Row>
        <F label="Vendor">
          <select style={input} value={partyId} onChange={(e) => setPartyId(e.target.value)}>
            {vendors.map((v) => <option key={v.id} value={v.id}>{v.name}</option>)}
          </select>
        </F>
        <F label="Vendor bill #">
          <input style={input} className="mono" value={billNumber}
            onChange={(e) => setBillNumber(e.target.value)} placeholder="e.g. INV-AWS-001" /></F>
        <F label="Category">
          <input style={input} value={category} onChange={(e) => setCategory(e.target.value)} /></F>
      </Row>
      <Row>
        <F label="Issue date"><input type="date" style={input} className="mono" value={issueDate}
          onChange={(e) => setIssueDate(e.target.value)} /></F>
        <F label="Due date"><input type="date" style={input} className="mono" value={dueDate}
          onChange={(e) => setDueDate(e.target.value)} /></F>
        <F label="Amount (incl. tax)"><input style={{ ...input, textAlign: "right" }} className="mono"
          value={amount} onChange={(e) => setAmount(e.target.value)} /></F>
        <F label="GST paid"><input style={{ ...input, textAlign: "right" }} className="mono" value={gst}
          onChange={(e) => setGst(e.target.value)} placeholder="0" /></F>
        <F label="TDS to withhold"><input style={{ ...input, textAlign: "right" }} className="mono"
          value={tds} onChange={(e) => setTds(e.target.value)} placeholder="0" /></F>
      </Row>
      <Row>
        <label style={{ display: "flex", alignItems: "center", gap: 6, fontSize: "var(--fs-sm)",
          color: "var(--text-2)", cursor: "pointer" }}>
          <input type="checkbox" checked={itc} onChange={(e) => setItc(e.target.checked)} />
          GST on this bill is <strong>ITC eligible</strong>
          <span style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>
            (claimable back against output GST)
          </span>
        </label>
        <F label="Notes"><input style={input} value={notes}
          onChange={(e) => setNotes(e.target.value)} /></F>
        <button onClick={submit} disabled={saving || !partyId}
          style={{ ...primary, height: 32, alignSelf: "end" }}>
          {saving ? "Creating…" : "Create"}
        </button>
      </Row>
    </FormBox>
  );
}

function NewClientForm({ onDone, onError }: { onDone: () => void; onError: (e: string) => void }) {
  const [name, setName] = useState("");
  const [email, setEmail] = useState("");
  const [phone, setPhone] = useState("");
  const [gstin, setGstin] = useState("");
  const [saving, setSaving] = useState(false);

  async function submit() {
    if (!name.trim()) { onError("Name is required"); return; }
    setSaving(true);
    try {
      await createClient({ name: name.trim(), email: email.trim() || null,
        phone: phone.trim() || null, gstin: gstin.trim() || null });
      onDone();
    } catch (e) { onError(String(e)); setSaving(false); }
  }

  return (
    <FormBox>
      <Row>
        <F label="Name"><input style={input} value={name}
          onChange={(e) => setName(e.target.value)} placeholder="Acme Corp / AWS India" /></F>
        <F label="Email"><input style={input} value={email}
          onChange={(e) => setEmail(e.target.value)} /></F>
        <F label="Phone"><input style={input} value={phone}
          onChange={(e) => setPhone(e.target.value)} /></F>
        <F label="GSTIN"><input style={{ ...input, textTransform: "uppercase" }} value={gstin}
          onChange={(e) => setGstin(e.target.value.toUpperCase())} maxLength={15} /></F>
        <button onClick={submit} disabled={saving}
          style={{ ...primary, height: 32, alignSelf: "end" }}>
          {saving ? "Adding…" : "Add"}
        </button>
      </Row>
    </FormBox>
  );
}

// ------------------------------------------------------------- Layout --

function FormBox({ children }: { children: React.ReactNode }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 10, padding: 14, marginBottom: 14,
      background: "var(--surface-sunken)", borderRadius: "var(--radius-sm)",
      border: "1px solid var(--border)" }}>
      {children}
    </div>
  );
}
function Row({ children }: { children: React.ReactNode }) {
  return <div style={{ display: "flex", gap: 10, flexWrap: "wrap", alignItems: "end" }}>{children}</div>;
}
function F({ label, children }: { label: string; children: React.ReactNode }) {
  return (
    <label style={{ display: "flex", flexDirection: "column", gap: 4, minWidth: 0 }}>
      <span style={{ fontSize: "var(--fs-xs)", color: "var(--text-3)" }}>{label}</span>
      {children}
    </label>
  );
}

// Keep a no-op export so other imports of outline don't break. (Unused here now.)
void outline;
