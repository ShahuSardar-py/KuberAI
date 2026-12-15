import { useEffect, useState, type FormEvent } from "react";
import Panel from "../components/Panel";
import { cell, input, outline, primary } from "../components/forms";
import { money } from "../lib/format";
import {
  createTransaction, deleteTransaction, getAccounts, getInvoices, getTransactions, linkTransaction,
  type Account, type Invoice, type Transaction,
} from "../lib/api";

const today = () => new Date().toLocaleDateString("en-CA"); // YYYY-MM-DD, local

const invoiceLabel = (i: Invoice) =>
  `${i.invoice_number} · ${i.client_name} · ${money(i.linkable)} open${i.status === "paid" ? " (marked paid)" : ""}`;

export default function RecordsPage() {
  const [rows, setRows] = useState<Transaction[] | null>(null);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [showForm, setShowForm] = useState(false);
  const [error, setError] = useState<string | null>(null);

  const refreshChoices = () => {
    getInvoices().then((all) => setInvoices(all.filter((i) => i.linkable > 0))).catch(() => {});
    getAccounts().then(setAccounts).catch(() => {});
  };
  useEffect(() => {
    getTransactions().then(setRows).catch((e) => setError(String(e)));
    refreshChoices();
  }, []);

  async function change(action: () => Promise<Transaction[]>) {
    setError(null);
    try {
      setRows(await action());
      refreshChoices();
      return true;
    } catch (e) {
      setError(String(e));
      return false;
    }
  }

  return (
    <div style={{ maxWidth: 1200, margin: "0 auto", display: "flex", flexDirection: "column", gap: 16 }}>
      {error && <div className="val-neg" style={{ fontSize: "var(--fs-sm)" }}>⚠ {error}</div>}
      <Panel title="Records" badge={rows ? `${rows.length}` : undefined}
        actions={<button style={primary} onClick={() => setShowForm((s) => !s)}>{showForm ? "Cancel" : "+ New record"}</button>}>
        {showForm && (
          <NewTransactionForm accounts={accounts} invoices={invoices}
            onSave={async (body) => { if (await change(() => createTransaction(body))) setShowForm(false); }} />
        )}
        {rows && rows.length === 0 && (
          <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>
            Nothing yet. Add one here, or upload records from the Ingestion page.
          </div>
        )}
        {rows && rows.length > 0 && (
          <div style={{ overflowX: "auto" }}>
            <table className="num" style={{ width: "100%", borderCollapse: "collapse", fontSize: "var(--fs-sm)" }}>
              <thead>
                <tr style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>
                  {["Date", "Party", "Account", "Amount", "Invoice", ""].map((h) => <th key={h} style={{ ...cell, fontWeight: 500 }}>{h}</th>)}
                </tr>
              </thead>
              <tbody>
                {rows.map((t) => (
                  <tr key={t.id} style={{ borderTop: "1px solid var(--border)" }}>
                    <td style={cell}>{t.date}</td>
                    <td style={cell}>
                      {t.party ?? "—"}
                      <div style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>
                        {[t.category, t.reference, t.notes, t.origin === "manual" ? "typed by hand" : "uploaded"].filter(Boolean).join(" · ")}
                      </div>
                    </td>
                    <td style={cell}>{t.account}</td>
                    <td style={{ ...cell, color: t.amount > 0 ? "var(--pos)" : "var(--neg)", whiteSpace: "nowrap" }}>
                      {t.amount > 0 ? "▲ credit " : "▼ debit "}{money(Math.abs(t.amount))}
                    </td>
                    <td style={cell}>
                      {t.invoices.join(", ")}
                      {t.amount > 0 && t.unlinked > 0 && invoices.length > 0 && (
                        <select value="" style={{ ...input, height: 26, maxWidth: 190, marginLeft: t.invoices.length ? 8 : 0 }}
                          onChange={(e) => { const id = e.target.value; if (id) change(() => linkTransaction(t.id, id)); }}>
                          <option value="">Link invoice…</option>
                          {invoices.map((i) => <option key={i.id} value={i.id}>{invoiceLabel(i)}</option>)}
                        </select>
                      )}
                    </td>
                    <td style={cell}>
                      <button style={{ ...outline, height: 26, padding: "0 10px" }}
                        onClick={() => { if (confirm("Delete this record?")) change(() => deleteTransaction(t.id)); }}>
                        Delete
                      </button>
                    </td>
                  </tr>
                ))}
              </tbody>
            </table>
          </div>
        )}
      </Panel>
    </div>
  );
}

function NewTransactionForm({ accounts, invoices, onSave }: {
  accounts: Account[]; invoices: Invoice[];
  onSave: (body: Parameters<typeof createTransaction>[0]) => Promise<void>;
}) {
  const [f, setF] = useState({ date: today(), direction: "credit" as "credit" | "debit", amount: "",
    account: "", party: "", description: "", category: "", reference: "", invoice_id: "" });
  const [busy, setBusy] = useState(false);
  const set = (patch: Partial<typeof f>) => setF((old) => ({ ...old, ...patch }));

  async function submit(e: FormEvent) {
    e.preventDefault();
    setBusy(true);
    await onSave({ ...f, amount: Number(f.amount), party: f.party || null, category: f.category || null,
      reference: f.reference || null, invoice_id: f.direction === "credit" && f.invoice_id ? f.invoice_id : null });
    setBusy(false);
  }

  const label = { display: "flex", flexDirection: "column", gap: 4, fontSize: "var(--fs-xs)", color: "var(--text-3)" } as const;

  return (
    <form onSubmit={submit} style={{ display: "grid", gridTemplateColumns: "repeat(4, minmax(0, 1fr))", gap: 12, marginBottom: 18 }}>
      <label style={label}>Type
        <select style={input} value={f.direction} onChange={(e) => set({ direction: e.target.value as "credit" | "debit" })}>
          <option value="credit">Credit (money in)</option>
          <option value="debit">Debit (money out)</option>
        </select>
      </label>
      <label style={label}>Amount
        <input style={input} type="number" min="0.01" step="0.01" required value={f.amount} onChange={(e) => set({ amount: e.target.value })} />
      </label>
      <label style={label}>Date
        <input style={input} type="date" required value={f.date} onChange={(e) => set({ date: e.target.value })} />
      </label>
      <label style={label}>Account
        <input style={input} required list="account-names" placeholder="e.g. HDFC Current" value={f.account} onChange={(e) => set({ account: e.target.value })} />
        <datalist id="account-names">{accounts.map((a) => <option key={a.id} value={a.name} />)}</datalist>
      </label>
      <label style={label}>Party (client / vendor)
        <input style={input} value={f.party} onChange={(e) => set({ party: e.target.value })} />
      </label>
      <label style={label}>Notes
        <input style={input} value={f.description} onChange={(e) => set({ description: e.target.value })} />
      </label>
      <label style={label}>Category
        <input style={input} value={f.category} onChange={(e) => set({ category: e.target.value })} />
      </label>
      <label style={label}>Reference
        <input style={input} value={f.reference} onChange={(e) => set({ reference: e.target.value })} />
      </label>
      <label style={label}>Invoice (credit only)
        <select style={input} disabled={f.direction !== "credit"} value={f.direction === "credit" ? f.invoice_id : ""}
          onChange={(e) => set({ invoice_id: e.target.value })}>
          <option value="">{invoices.length ? "None" : "No open invoices"}</option>
          {invoices.map((i) => <option key={i.id} value={i.id}>{invoiceLabel(i)}</option>)}
        </select>
      </label>
      <div style={{ gridColumn: "1 / -1" }}>
        <button type="submit" style={primary} disabled={busy}>{busy ? "Saving…" : "Save record"}</button>
      </div>
    </form>
  );
}
