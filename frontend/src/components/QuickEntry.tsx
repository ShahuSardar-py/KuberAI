import { useEffect, useMemo, useRef, useState } from "react";
import type { Account, Invoice, NewTransaction, Transaction } from "../lib/api";
import { money } from "../lib/format";
import { input } from "./forms";

type Field = "date" | "direction" | "amount" | "party" | "category" | "account" | "reference" | "gst" | "tds" | "notes" | "invoice";
const ORDER: Field[] = ["date", "direction", "amount", "party", "category", "account", "reference", "gst", "tds", "notes", "invoice"];
const MEMORY = "kuberai.quickentry";
const LISTS: Partial<Record<Field, string>> = {
  party: "qe-party", category: "qe-category", account: "qe-account", invoice: "qe-invoice",
};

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
  if (!text.trim()) return null; // blank is fine
  return parseAmount(text) ?? (Number(text.replace(/[₹,\s]/g, "")) === 0 ? 0 : undefined); // undefined = unreadable
}

function parseAmount(text: string): number | null {
  const n = Number(text.replace(/[₹,\s]/g, ""));
  return text.trim() && Number.isFinite(n) && n > 0 ? n : null;
}

const direct = (c: string): "credit" | "debit" | null =>
  ["c", "+", "i"].includes(c) ? "credit" : ["d", "-", "o"].includes(c) ? "debit" : null;

export default function QuickEntry({ accounts, invoices, recent, onSave }: {
  accounts: Account[]; invoices: Invoice[]; recent: Transaction[];
  onSave: (body: NewTransaction) => Promise<boolean>;
}) {
  const saved = useMemo(() => {
    try { return JSON.parse(localStorage.getItem(MEMORY) ?? "{}"); } catch { return {}; }
  }, []);
  const [date, setDate] = useState<string>(saved.date ?? "");
  const [direction, setDirection] = useState<"credit" | "debit">(saved.direction ?? "debit");
  const [account, setAccount] = useState<string>(saved.account ?? "");
  const [amount, setAmount] = useState("");
  const [party, setParty] = useState("");
  const [category, setCategory] = useState("");
  const [reference, setReference] = useState("");
  const [gst, setGst] = useState("");
  const [tds, setTds] = useState("");
  const [notes, setNotes] = useState("");
  const [invoiceNo, setInvoiceNo] = useState("");
  const [message, setMessage] = useState<{ text: string; bad?: boolean } | null>(null);
  const [busy, setBusy] = useState(false);
  const refs = useRef<Record<Field, HTMLInputElement | null>>({} as never);

  const focus = (f: Field) => { refs.current[f]?.focus(); refs.current[f]?.select(); };

  // Defaults: the only account, else the most recent one used.
  useEffect(() => {
    if (!account && accounts.length === 1) setAccount(accounts[0].name);
  }, [accounts, account]);

  const resolvedDate = parseDate(date);
  const names = (pick: (t: Transaction) => string | null) =>
    [...new Set(recent.map(pick).filter((v): v is string => !!v))];
  const parties = useMemo(() => names((t) => t.party), [recent]);
  const categories = useMemo(() => names((t) => t.category), [recent]);
  const openInvoices = invoices.filter((i) => i.linkable > 0);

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

  function clear() {
    setAmount(""); setParty(""); setCategory(""); setReference(""); setGst(""); setTds(""); setNotes(""); setInvoiceNo(""); setMessage(null);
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
    let invoice_id: string | null = null;
    if (invoiceNo.trim()) {
      const hit = openInvoices.find((i) => i.invoice_number.toLowerCase() === invoiceNo.trim().toLowerCase());
      if (!hit) return fail(`No open invoice ${invoiceNo}`, "invoice");
      if (direction !== "credit") return fail("Only a credit can be linked to an invoice", "invoice");
      invoice_id = hit.id;
    }
    setBusy(true);
    const ok = await onSave({
      date: when, direction, amount: value, account: account.trim(), description: notes.trim(),
      party: party.trim() || null, category: category.trim() || null, reference: reference.trim() || null, gst_amount: gstValue, tds_amount: tdsValue, invoice_id,
    });
    setBusy(false);
    if (!ok) return;
    localStorage.setItem(MEMORY, JSON.stringify({ date: date.trim() ? when : "", direction, account: account.trim() }));
    setMessage({ text: `Saved ${direction === "credit" ? "▲" : "▼"} ${money(value)}${party ? ` · ${party}` : ""}` });
    setAmount(""); setParty(""); setCategory(""); setReference(""); setGst(""); setTds(""); setNotes(""); setInvoiceNo("");
    focus("amount");
  }

  function keys(field: Field) {
    return (e: React.KeyboardEvent<HTMLInputElement>) => {
      if (e.key === "Enter" && (e.metaKey || e.ctrlKey)) { e.preventDefault(); save(); return; }
      if (e.key === "Escape") { e.preventDefault(); clear(); (e.target as HTMLElement).blur(); return; }
      if (e.key === "ArrowLeft" || e.key === "ArrowRight") {
        e.preventDefault();
        const fields = ORDER.filter((f) => f !== "invoice" || direction === "credit");
        const to = fields[fields.indexOf(field) + (e.key === "ArrowRight" ? 1 : -1)];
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
      const i = ORDER.indexOf(field);
      const last = field === "invoice" || (field === "notes" && direction === "debit");
      if (field === "date" && !parseDate(date)) { setMessage({ text: "Date not understood — try 5, 5/12, t or y", bad: true }); return; }
      if (field === "amount" && parseAmount(amount) === null) { setMessage({ text: "Enter an amount", bad: true }); return; }
      if (last) save(); else focus(ORDER[i + 1] === "invoice" && direction === "debit" ? "notes" : ORDER[i + 1]);
    };
  }

  const cellStyle = { display: "flex", flexDirection: "column", gap: 3, fontSize: "var(--fs-xs)", color: "var(--text-3)" } as const;
  const box = (f: Field, width: number, value: string, set: (v: string) => void, extra: object = {}) => (
    <input ref={(el) => { refs.current[f] = el; }} value={value} onChange={(e) => { set(e.target.value); setMessage(null); }}
      list={LISTS[f]} onKeyDown={keys(f)} onFocus={(e) => e.target.select()} autoComplete="off"
      style={{ ...input, width, ...extra }} />
  );

  return (
    <div style={{ marginBottom: 16, padding: 12, border: "1px solid var(--border)", borderRadius: "var(--radius-sm)",
      background: "var(--surface-2)" }}>
      <div style={{ display: "flex", flexWrap: "wrap", gap: 10, alignItems: "flex-end" }}>
        <label style={cellStyle}>Date
          {box("date", 96, date, setDate, { placeholder: "today" })}
        </label>
        <label style={cellStyle}>C / D
          {box("direction", 64, direction === "credit" ? "▲ in" : "▼ out", () => {}, {
            cursor: "pointer", fontWeight: 600, caretColor: "transparent", color: direction === "credit" ? "var(--pos)" : "var(--neg)" })}
        </label>
        <label style={cellStyle}>Amount
          {box("amount", 110, amount, setAmount, { textAlign: "right", fontFamily: "var(--font-mono)" })}
        </label>
        <label style={cellStyle}>Party
          {box("party", 150, party, setParty, { }) }
        </label>
        <label style={cellStyle}>Category
          {box("category", 130, category, setCategory)}
        </label>
        <label style={cellStyle}>Account
          {box("account", 130, account, setAccount)}
        </label>
        <label style={cellStyle}>Reference
          {box("reference", 110, reference, setReference)}
        </label>
        <label style={cellStyle}>GST
          {box("gst", 80, gst, setGst, { textAlign: "right", fontFamily: "var(--font-mono)" })}
        </label>
        <label style={cellStyle}>TDS
          {box("tds", 80, tds, setTds, { textAlign: "right", fontFamily: "var(--font-mono)" })}
        </label>
        <label style={{ ...cellStyle, flex: 1, minWidth: 140 }}>Notes
          {box("notes", 0, notes, setNotes, { width: "100%" })}
        </label>
        {direction === "credit" && (
          <label style={cellStyle}>Invoice
            {box("invoice", 100, invoiceNo, setInvoiceNo, { placeholder: "optional" })}
          </label>
        )}
        <button type="button" onClick={save} disabled={busy} tabIndex={-1} style={{
          height: 32, padding: "0 14px", background: "var(--accent)", color: "var(--on-accent)", border: "none",
          borderRadius: "var(--radius-sm)", fontWeight: 600, fontSize: "var(--fs-sm)", cursor: "pointer" }}>
          {busy ? "…" : "Save"}
        </button>
      </div>
      <datalist id="qe-party">{parties.map((p) => <option key={p} value={p} />)}</datalist>
      <datalist id="qe-category">{categories.map((c) => <option key={c} value={c} />)}</datalist>
      <datalist id="qe-account">{accounts.map((a) => <option key={a.id} value={a.name} />)}</datalist>
      <datalist id="qe-invoice">{openInvoices.map((i) => <option key={i.id} value={i.invoice_number}>{i.client_name}</option>)}</datalist>
      <div className="mono" style={{ marginTop: 8, display: "flex", gap: 16, flexWrap: "wrap", fontSize: "var(--fs-xs)",
        color: message?.bad ? "var(--neg)" : "var(--text-3)" }}>
        <span>{message ? message.text : resolvedDate ? `Date → ${resolvedDate}` : "Date not understood"}</span>
        <KeyHelp />
      </div>
    </div>
  );
}

const SHORTCUTS: [string, string][] = [
  ["Enter", "save field, go to next"],
  ["Enter (last field)", "save the record"],
  ["⌘/Ctrl + Enter", "save now, from any field"],
  ["← / →", "previous / next field"],
  ["C or +  ·  D or -", "credit / debit"],
  ["↑ ↓ or Space", "flip credit / debit"],
  ["t  ·  y  ·  5  ·  5/12", "date: today, yesterday, day, day/month"],
  ["N", "jump to this row"],
  ["Esc", "clear the row"],
];

function KeyHelp() {
  const [open, setOpen] = useState(false);
  return (
    <span style={{ position: "relative", display: "inline-flex" }}
      onMouseEnter={() => setOpen(true)} onMouseLeave={() => setOpen(false)}>
      <button type="button" tabIndex={-1} aria-label="Keyboard shortcuts" onFocus={() => setOpen(true)} onBlur={() => setOpen(false)}
        style={{ width: 18, height: 18, borderRadius: "50%", border: "1px solid var(--border-strong)",
          background: "transparent", color: "var(--text-3)", fontSize: 11, fontWeight: 700, cursor: "help", padding: 0 }}>
        i
      </button>
      {open && (
        <div role="tooltip" style={{ position: "absolute", left: 24, bottom: -4, zIndex: 20, width: 330, padding: "10px 12px",
          background: "var(--surface)", border: "1px solid var(--border-strong)", borderRadius: "var(--radius-sm)",
          boxShadow: "0 6px 20px rgba(0,0,0,.18)", color: "var(--text-2)" }}>
          <div style={{ fontWeight: 600, marginBottom: 6, color: "var(--text)" }}>Keyboard shortcuts</div>
          {SHORTCUTS.map(([k, what]) => (
            <div key={k} style={{ display: "flex", justifyContent: "space-between", gap: 12, padding: "2px 0" }}>
              <span style={{ color: "var(--text)", whiteSpace: "nowrap" }}>{k}</span>
              <span style={{ textAlign: "right" }}>{what}</span>
            </div>
          ))}
        </div>
      )}
    </span>
  );
}
