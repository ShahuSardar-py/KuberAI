import { useEffect, useState } from "react";
import Panel from "../components/Panel";
import QuickEntry from "../components/QuickEntry";
import { cell, input, outline, primary } from "../components/forms";
import { money } from "../lib/format";
import {
  createTransaction, deleteTransaction, getAccounts, getBills, getClients, getInvoices, getTransactions,
  linkTransaction, type Account, type Bill, type Client, type Invoice, type Transaction,
} from "../lib/api";


const invoiceLabel = (i: Invoice) =>
  `${i.invoice_number} · ${i.client_name} · ${money(i.linkable)} open${i.status === "paid" ? " (marked paid)" : ""}`;

export default function RecordsPage() {
  const [rows, setRows] = useState<Transaction[] | null>(null);
  const [invoices, setInvoices] = useState<Invoice[]>([]);
  const [bills, setBills] = useState<Bill[]>([]);
  const [clients, setClients] = useState<Client[]>([]);
  const [accounts, setAccounts] = useState<Account[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [selecting, setSelecting] = useState(false);
  const [selected, setSelected] = useState<Set<string>>(new Set());

  const refreshChoices = () => {
    getInvoices().then((all) => setInvoices(all.filter((i) => i.linkable > 0))).catch(() => {});
    getBills().then((all) => setBills(all.filter((b) => b.linkable > 0))).catch(() => {});
    getClients().then(setClients).catch(() => {});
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

  function toggleSelect(id: string) {
    setSelected((prev) => {
      const next = new Set(prev);
      if (next.has(id)) next.delete(id); else next.add(id);
      return next;
    });
  }

  function toggleAll() {
    if (!rows) return;
    if (selected.size === rows.length) {
      setSelected(new Set());
    } else {
      setSelected(new Set(rows.map((r) => r.id)));
    }
  }

  function exitActions() {
    setSelecting(false);
    setSelected(new Set());
  }

  async function bulkDelete() {
    if (selected.size === 0) return;
    const count = selected.size;
    if (!confirm(`Delete ${count} record${count > 1 ? "s" : ""}?`)) return;
    setError(null);
    try {
      let latest: Transaction[] = rows ?? [];
      for (const id of selected) {
        latest = await deleteTransaction(id);
      }
      setRows(latest);
      refreshChoices();
      exitActions();
    } catch (e) {
      setError(String(e));
      setRows(await getTransactions().catch(() => rows ?? []));
      refreshChoices();
    }
  }

  const allSelected = rows != null && rows.length > 0 && selected.size === rows.length;

  return (
    <div style={{ maxWidth: 1200, margin: "0 auto", display: "flex", flexDirection: "column", gap: 16 }}>
      {error && <div className="val-neg" style={{ fontSize: "var(--fs-sm)" }}>⚠ {error}</div>}
      <Panel title="Records" badge={rows ? `${rows.length}` : undefined}>
        <QuickEntry accounts={accounts} invoices={invoices} bills={bills} clients={clients}
          onSave={(body) => change(() => createTransaction(body))} />

        {rows && rows.length > 0 && (
          <div style={{ display: "flex", alignItems: "center", gap: 8, marginBottom: 4 }}>
            {!selecting ? (
              <button style={{ ...outline, height: 26, padding: "0 10px", fontSize: "var(--fs-xs)" }}
                onClick={() => setSelecting(true)}>
                Actions
              </button>
            ) : (
              <>
                <button style={{ ...outline, height: 26, padding: "0 10px", fontSize: "var(--fs-xs)" }}
                  onClick={exitActions}>
                  Cancel
                </button>
                <button style={{ ...outline, height: 26, padding: "0 10px", fontSize: "var(--fs-xs)" }}
                  onClick={toggleAll}>
                  {allSelected ? "Deselect all" : "Select all"}
                </button>
                {selected.size > 0 && (
                  <button style={{
                    ...primary, height: 26, padding: "0 10px", fontSize: "var(--fs-xs)",
                    background: "var(--neg)", color: "#fff",
                  }} onClick={bulkDelete}>
                    Delete {selected.size} record{selected.size > 1 ? "s" : ""}
                  </button>
                )}
                {selected.size > 0 && (
                  <span style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>
                    {selected.size} selected
                  </span>
                )}
              </>
            )}
          </div>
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
                  {selecting && (
                    <th style={{ ...cell, width: 32, textAlign: "center" }}>
                      <input type="checkbox" checked={allSelected} onChange={toggleAll}
                        style={{ cursor: "pointer" }} />
                    </th>
                  )}
                  {["Date", "Party", "Account", "Amount", "Invoice"].map((h) => (
                    <th key={h} style={{ ...cell, fontWeight: 500 }}>{h}</th>
                  ))}
                </tr>
              </thead>
              <tbody>
                {rows.map((t) => (
                  <tr key={t.id} style={{
                    borderTop: "1px solid var(--border)",
                    background: selected.has(t.id) ? "var(--surface-2)" : undefined,
                    cursor: selecting ? "pointer" : undefined,
                  }} onClick={selecting ? () => toggleSelect(t.id) : undefined}>
                    {selecting && (
                      <td style={{ ...cell, width: 32, textAlign: "center" }}>
                        <input type="checkbox" checked={selected.has(t.id)}
                          onChange={() => toggleSelect(t.id)}
                          onClick={(e) => e.stopPropagation()}
                          style={{ cursor: "pointer" }} />
                      </td>
                    )}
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
                      {!selecting && t.amount > 0 && t.unlinked > 0 && invoices.length > 0 && (
                        <select value="" style={{ ...input, height: 26, maxWidth: 190, marginLeft: t.invoices.length ? 8 : 0 }}
                          onChange={(e) => { const id = e.target.value; if (id) change(() => linkTransaction(t.id, id)); }}>
                          <option value="">Link invoice…</option>
                          {invoices.map((i) => <option key={i.id} value={i.id}>{invoiceLabel(i)}</option>)}
                        </select>
                      )}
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
