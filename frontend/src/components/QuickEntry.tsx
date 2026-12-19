import { useEffect, useMemo, useRef, useState } from "react";
import type { Account, Bill, Client, Invoice, NewTransaction } from "../lib/api";
import { money } from "../lib/format";
import { input } from "./forms";

type Field =
  | "date" | "direction" | "amount" | "party" | "partyNew" | "category"
  | "account" | "reference" | "gst" | "tds" | "notes" | "invoice" | "bill";
const BASE_ORDER: Field[] = [
  "date", "direction", "amount", "party", "partyNew", "category", "account",
  "reference", "gst", "tds", "notes", "invoice", "bill",
];
const MEMORY = "kuberai.quickentry";
const OTHER = "__other__";
const NONE = "";

type Focusable = HTMLInputElement | HTMLSelectElement;
const iso = (d: Date) => d.toLocaleDateString("en-CA");

/** "t" today, "y" yesterday, "5" the 5th of this month, "5/12" or "5/12/26", or YYYY-MM-DD. */
export function parseDate(text: string, now = new Date()): string | null {
  const t = text.trim().toLowerCase();
  if (t === "" || t === "t") return iso(now);
  if (t === "y") return iso(new Date(now.getFullYear(), now.getMonth(), now.getDate() - 1));
  if (/^\d{4}-\d{2}-\d{2}$/.test(t)) return Number.isNaN(Date.parse(t)) ? null : t;
  const m = t.match(/^(\d{1,2})(?:[/.-](\d{1,2})(?:[/.-](\d{2}|\d{4}))?)?$/);
  if (!m) return null;
  const day = Number(m[1]);
  const month = m[2] ? Number(m[2]) - 1 : now.getMonth();
  const year = m[3] ? (m[3].length === 2 ? 2000 + Number(m[3]) : Number(m[3])) : now.getFullYear();
  const d = new Date(year, month, day);
  return d.getDate() === day && d.getMonth() === month ? iso(d) : null;
}

function parseOptional(text: string): number | null | undefined {
  if (!text.trim()) return null;
  return parseAmount(text) ?? (Number(text.replace(/[₹,\s]/g, "")) === 0 ? 0 : undefined);
}

function parseAmount(text: string): number | null {
  const n = Number(text.replace(/[₹,\s]/g, ""));
  return text.trim() && Number.isFinite(n) && n > 0 ? n : null;
}

const direct = (c: string): "credit" | "debit" | null =>
  ["c", "+", "i"].includes(c) ? "credit" : ["d", "-", "o"].includes(c) ? "debit" : null;

export default function QuickEntry({ accounts, invoices, bills, clients, onSave }: {
  accounts: Account[]; invoices: Invoice[]; bills: Bill[]; clients: Client[];
  onSave: (body: NewTransaction) => Promise<boolean>;
}) {
  const saved = useMemo(() => {
    try { return JSON.parse(localStorage.getItem(MEMORY) ?? "{}"); } catch { return {}; }
  }, []);
  const [date, setDate] = useState<string>(saved.date ?? "");
  const [direction, setDirection] = useState<"credit" | "debit">(saved.direction ?? "debit");
  const [account, setAccount] = useState<string>(saved.account ?? "");
  const [amount, setAmount] = useState("");
  const [partyChoice, setPartyChoice] = useState<string>(NONE); // client_id, or OTHER, or ""
  const [partyNew, setPartyNew] = useState("");                 // free-text when partyChoice === OTHER
  const [category, setCategory] = useState("");
  const [reference, setReference] = useState("");
  const [gst, setGst] = useState("");
  const [tds, setTds] = useState("");
  const [notes, setNotes] = useState("");
  const [invoiceId, setInvoiceId] = useState("");
  const [billId, setBillId] = useState("");
  const [message, setMessage] = useState<{ text: string; bad?: boolean } | null>(null);
  const [busy, setBusy] = useState(false);
  const refs = useRef<Partial<Record<Field, Focusable | null>>>({});

  const focus = (f: Field) => {
    const el = refs.current[f];
    if (el) { el.focus(); if ("select" in el) (el as HTMLInputElement).select?.(); }
  };

  useEffect(() => {
    if (!account && accounts.length === 1) setAccount(accounts[0].name);
  }, [accounts, account]);

  const resolvedDate = parseDate(date);
  const partyName = partyChoice === OTHER
    ? partyNew.trim()
    : clients.find((c) => c.id === partyChoice)?.name ?? "";

  // Fields visible depend on direction (invoice only on credit, bill only on debit) and party choice.
  const visibleOrder: Field[] = BASE_ORDER.filter((f) => {
    if (f === "partyNew") return partyChoice === OTHER;
    if (f === "invoice") return direction === "credit";
    if (f === "bill") return direction === "debit";
    return true;
  });

  const openInvoices = invoices.filter((i) => i.linkable > 0);
  const openBills = bills.filter((b) => b.linkable > 0);

  // N focuses the entry row from anywhere on the page.
  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      const el = e.target as HTMLElement;
      if (/INPUT|TEXTAREA|SELECT/.test(el.tagName) || e.metaKey || e.ctrlKey || e.altKey) return;
      if (e.key.toLowerCase() === "n") { e.preventDefault(); focus(amount ? "amount" : "date"); }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, [amount]);

  function clearAll() {
    setAmount(""); setPartyChoice(NONE); setPartyNew(""); setCategory("");
    setReference(""); setGst(""); setTds(""); setNotes(""); setInvoiceId(""); setBillId("");
    setMessage(null);
  }

  async function save() {
    const when = parseDate(date);
    const value = parseAmount(amount);
    const fail = (text: string, f: Field) => { setMessage({ text, bad: true }); focus(f); };
    if (!when) return fail("Date not understood — try 5, 5/12, t or y", "date");
    if (value === null) return fail("Enter an amount", "amount");
    if (!account.trim()) return fail("Enter an account", "account");
    const gstValue = parseOptional(gst);
    const tdsValue = parseOptional(tds);
    if (gstValue === undefined) return fail("GST is not a number", "gst");
    if (tdsValue === undefined) return fail("TDS is not a number", "tds");
    if ((gstValue ?? 0) > value) return fail("GST cannot exceed the amount", "gst");
    if ((tdsValue ?? 0) > value) return fail("TDS cannot exceed the amount", "tds");

    setBusy(true);
    const ok = await onSave({
      date: when, direction, amount: value, account: account.trim(), description: notes.trim(),
      party: partyName || null, category: category.trim() || null,
      reference: reference.trim() || null, gst_amount: gstValue, tds_amount: tdsValue,
      invoice_id: direction === "credit" ? invoiceId || null : null,
      bill_id: direction === "debit" ? billId || null : null,
    });
    setBusy(false);
    if (!ok) return;
    localStorage.setItem(MEMORY, JSON.stringify({
      date: date.trim() ? when : "", direction, account: account.trim(),
    }));
    setMessage({ text: `Saved ${direction === "credit" ? "▲" : "▼"} ${money(value)}${partyName ? ` · ${partyName}` : ""}` });
    clearAll();
    focus("amount");
  }

  // Keyboard behaviour: Enter → next visible field, Enter on last → save; Ctrl/Cmd+Enter → save;
  // ← / → → previous / next visible field; Esc → clear.
  function keys(field: Field) {
    return (e: React.KeyboardEvent<Focusable>) => {
      if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) { e.preventDefault(); save(); return; }
      if (e.key === "Escape") { e.preventDefault(); clearAll(); (e.target as HTMLElement).blur(); return; }
      if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
        if ((e.target as HTMLElement).tagName === "SELECT") return; // let the select change its value
        e.preventDefault();
        const to = visibleOrder[visibleOrder.indexOf(field) + (e.key === "ArrowRight" ? 1 : -1)];
        if (to) focus(to);
        return;
      }
      if (field === "direction") {
        const next = direct(e.key.toLowerCase());
        if (next) { e.preventDefault(); setDirection(next); return; }
        if (e.key === "ArrowUp" || e.key === "ArrowDown" || e.key === " ") {
          e.preventDefault(); setDirection((d) => (d === "credit" ? "debit" : "credit")); return;
        }
      }
      if (e.key !== "Enter") return;
      e.preventDefault();
      if (field === "date" && !parseDate(date)) {
        setMessage({ text: "Date not understood — try 5, 5/12, t or y", bad: true }); return;
      }
      if (field === "amount" && parseAmount(amount) === null) {
        setMessage({ text: "Enter an amount", bad: true }); return;
      }
      const idx = visibleOrder.indexOf(field);
      if (idx === visibleOrder.length - 1) save(); else focus(visibleOrder[idx + 1]);
    };
  }

  const cellStyle = {
    display: "flex", flexDirection: "column", gap: 3, fontSize: "var(--fs-xs)", color: "var(--text-3)",
  } as const;

  const textBox = (f: Field, width: number, value: string, set: (v: string) => void, extra: object = {}) => (
    <input ref={(el) => { refs.current[f] = el; }} value={value}
      onChange={(e) => { set(e.target.value); setMessage(null); }}
      onKeyDown={keys(f)} onFocus={(e) => e.target.select()} autoComplete="off"
      style={{ ...input, width, ...extra }} />
  );

  const selectBox = (
    f: Field, width: number, value: string, set: (v: string) => void, options: React.ReactNode,
  ) => (
    <select ref={(el) => { refs.current[f] = el; }} value={value}
      onChange={(e) => { set(e.target.value); setMessage(null); }} onKeyDown={keys(f)}
      style={{ ...input, width, cursor: "pointer" }}>{options}</select>
  );

  return (
    <div style={{ marginBottom: 16, padding: 12, border: "1px solid var(--border)",
      borderRadius: "var(--radius-sm)", background: "var(--surface-2)" }}>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 10, alignItems: "flex-end" }}>
        <label style={cellStyle}>Date
          {textBox("date", 96, date, setDate, { placeholder: "today" })}
        </label>
        <label style={cellStyle}>C / D
          {textBox("direction", 64, direction === "credit" ? "▲ in" : "▼ out", () => {}, {
            cursor: "pointer", fontWeight: 600, caretColor: "transparent",
            color: direction === "credit" ? "var(--pos)" : "var(--neg)" })}
        </label>
        <label style={cellStyle}>Amount
          {textBox("amount", 110, amount, setAmount, {
            textAlign: "right", fontFamily: "var(--font-mono)" })}
        </label>

        <label style={cellStyle}>Party
          {selectBox("party", 170, partyChoice, (v) => {
            setPartyChoice(v);
            if (v !== OTHER) setPartyNew("");
          }, (
            <>
              <option value={NONE}>— None —</option>
              {clients.length > 0 && (
                <optgroup label="Clients & vendors">
                  {clients.map((c) => <option key={c.id} value={c.id}>{c.name}</option>)}
                </optgroup>
              )}
              <option value={OTHER}>— Other (type a name) —</option>
            </>
          ))}
        </label>
        {partyChoice === OTHER && (
          <label style={cellStyle}>New party name
            {textBox("partyNew", 170, partyNew, setPartyNew, { placeholder: "typed name" })}
          </label>
        )}

        <label style={cellStyle}>Category
          {textBox("category", 130, category, setCategory)}
        </label>
        <label style={cellStyle}>Account
          {selectBox("account", 150, account, setAccount, (
            <>
              <option value="">— Pick —</option>
              {accounts.map((a) => <option key={a.id} value={a.name}>{a.name}</option>)}
            </>
          ))}
        </label>
        <label style={cellStyle}>Reference
          {textBox("reference", 110, reference, setReference)}
        </label>
        <label style={cellStyle}>GST
          {textBox("gst", 80, gst, setGst, { textAlign: "right", fontFamily: "var(--font-mono)" })}
        </label>
        <label style={cellStyle}>TDS
          {textBox("tds", 80, tds, setTds, { textAlign: "right", fontFamily: "var(--font-mono)" })}
        </label>
        <label style={{ ...cellStyle, flex: 1, minWidth: 140 }}>Notes
          {textBox("notes", 0, notes, setNotes, { width: "100%" })}
        </label>

        {direction === "credit" && (
          <label style={cellStyle}>Link to invoice
            {selectBox("invoice", 240, invoiceId, setInvoiceId, (
              <>
                <option value="">— None —</option>
                {openInvoices.length === 0
                  ? <option disabled>No open invoices</option>
                  : openInvoices.map((i) => (
                      <option key={i.id} value={i.id}>
                        {i.invoice_number} · {i.client_name} · {money(i.linkable)} open
                      </option>
                    ))}
              </>
            ))}
          </label>
        )}

        {direction === "debit" && (
          <label style={cellStyle}>Link to vendor bill
            {selectBox("bill", 240, billId, setBillId, (
              <>
                <option value="">— None —</option>
                {openBills.length === 0
                  ? <option disabled>No open vendor bills</option>
                  : openBills.map((b) => (
                      <option key={b.id} value={b.id}>
                        {b.bill_number} · {b.party_name} · {money(b.linkable)} open
                      </option>
                    ))}
              </>
            ))}
          </label>
        )}

        <button type="button" onClick={save} disabled={busy} tabIndex={-1} style={{
          height: 32, padding: "0 14px", background: "var(--accent)", color: "var(--on-accent)",
          border: "none", borderRadius: "var(--radius-sm)", fontWeight: 600, fontSize: "var(--fs-sm)",
          cursor: "pointer" }}>
          {busy ? "…" : "Save"}
        </button>
      </div>

      <div className="mono" style={{ marginTop: 8, display: "flex", gap: 16, flexWrap: "wrap",
        fontSize: "var(--fs-xs)", color: message?.bad ? "var(--neg)" : "var(--text-3)" }}>
        <span>{message ? message.text : resolvedDate ? `Date → ${resolvedDate}` : "Date not understood"}</span>
        <KeyHelp />
      </div>
    </div>
  );
}

// -------------------------------------------------- tiny info tooltip ---

const SHORTCUTS: [string, string][] = [
  ["Enter", "next field (save on the last)"],
  ["Ctrl/Cmd+Enter", "save from any field"],
  ["← / →", "previous / next field (in text boxes)"],
  ["c / d / +/−", "toggle credit/debit"],
  ["Esc", "clear the row"],
  ["N", "jump back here"],
];

function KeyHelp() {
  return (
    <span style={{ position: "relative", display: "inline-flex", alignItems: "center" }}>
      <span tabIndex={0} aria-label="Keyboard shortcuts" style={{
        width: 16, height: 16, borderRadius: 8, border: "1px solid var(--border-strong)",
        display: "inline-flex", alignItems: "center", justifyContent: "center",
        fontSize: 10, fontWeight: 700, color: "var(--text-3)", cursor: "help",
        background: "var(--surface)",
      }}>i</span>
      <span style={{
        position: "absolute", bottom: "calc(100% + 6px)", left: 0, minWidth: 260,
        background: "var(--surface)", border: "1px solid var(--border-strong)",
        borderRadius: "var(--radius-sm)", boxShadow: "0 6px 20px rgba(10, 12, 16, 0.18)",
        padding: "8px 10px", fontSize: "var(--fs-xs)", color: "var(--text-2)",
        opacity: 0, visibility: "hidden", transition: "opacity 120ms", zIndex: 10,
      }} className="keyhelp">
        <strong style={{ display: "block", marginBottom: 4, color: "var(--text)" }}>Shortcuts</strong>
        {SHORTCUTS.map(([k, v]) => (
          <div key={k} style={{ display: "flex", gap: 10, justifyContent: "space-between" }}>
            <span className="mono">{k}</span><span>{v}</span>
          </div>
        ))}
      </span>
      <style>{`
        span:has(> span[aria-label="Keyboard shortcuts"]:hover) > .keyhelp,
        span:has(> span[aria-label="Keyboard shortcuts"]:focus) > .keyhelp
          { opacity: 1; visibility: visible; }
      `}</style>
    </span>
  );
}
