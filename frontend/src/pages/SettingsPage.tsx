import { useEffect, useState } from "react";
import Panel from "../components/Panel";
import { cell, input, outline, primary } from "../components/forms";
import { money } from "../lib/format";
import { useSettings } from "../lib/useSettings";
import {
  archiveAccount, createAccount, CURRENCIES, CURRENCY_SYMBOLS, deleteAccount, getAccounts,
  updateAccount, updateOpeningBalance, updateSettings,
  type Account, type AccountKind, type Currency,
} from "../lib/api";

type Tab = "business" | "accounts";

const MONTHS = ["January", "February", "March", "April", "May", "June", "July", "August", "September",
  "October", "November", "December"];
const longDate = (iso: string) =>
  new Date(`${iso}T00:00:00`).toLocaleDateString(undefined, { day: "numeric", month: "short", year: "numeric" });

const KIND_LABEL: Record<AccountKind, string> = {
  current: "Current", savings: "Savings", credit_card: "Credit card", cash: "Cash", other: "Other",
};
const KINDS: AccountKind[] = ["current", "savings", "credit_card", "cash", "other"];

export default function SettingsPage() {
  const [tab, setTab] = useState<Tab>("business");
  return (
    <div style={{ maxWidth: 900, margin: "0 auto", display: "flex", flexDirection: "column", gap: 16 }}>
      <div style={{ display: "flex", gap: 4, borderBottom: "1px solid var(--border)" }}>
        {([["business", "Business"], ["accounts", "Bank accounts"]] as [Tab, string][]).map(([t, label]) => (
          <button key={t} onClick={() => setTab(t)} style={{
            padding: "10px 14px", border: "none", background: "transparent", cursor: "pointer",
            fontSize: "var(--fs-md)", fontWeight: 600,
            color: tab === t ? "var(--accent-hover)" : "var(--text-3)",
            borderBottom: tab === t ? "2px solid var(--accent)" : "2px solid transparent",
            marginBottom: -1,
          }}>{label}</button>
        ))}
      </div>
      {tab === "business" && <BusinessTab />}
      {tab === "accounts" && <AccountsTab />}
    </div>
  );
}

// ------------------------------------------------------------ Business tab --

function BusinessTab() {
  const { settings, refresh } = useSettings();
  const [name, setName] = useState(settings.business_name);
  const [currency, setCurrency] = useState<Currency>(settings.base_currency as Currency);
  const [gstin, setGstin] = useState(settings.gstin ?? "");
  const [fyMonth, setFyMonth] = useState(settings.fy_start_month);
  const [saving, setSaving] = useState(false);
  const [note, setNote] = useState<string | null>(null);
  const [error, setError] = useState<string | null>(null);

  useEffect(() => {
    setName(settings.business_name);
    setCurrency(settings.base_currency as Currency);
    setGstin(settings.gstin ?? "");
    setFyMonth(settings.fy_start_month);
  }, [settings]);

  const dirty = name.trim() !== settings.business_name || currency !== settings.base_currency
    || (gstin.trim().toUpperCase() !== (settings.gstin ?? "")) || fyMonth !== settings.fy_start_month;

  async function save() {
    setSaving(true); setError(null); setNote(null);
    try {
      await updateSettings({
        business_name: name, base_currency: currency, fy_start_month: fyMonth,
        gstin: gstin.trim() === "" && settings.gstin === null ? undefined : gstin,
      });
      refresh();
      setNote("Saved.");
    } catch (e) {
      setError(String(e));
    } finally {
      setSaving(false);
    }
  }

  return (
    <Panel title="Business" actions={
      <span style={{ display: "flex", gap: 8, alignItems: "center", marginLeft: "auto" }}>
        {note && <span style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>{note}</span>}
        {dirty && <button style={{ ...primary, height: 30 }} onClick={save} disabled={saving}>
          {saving ? "Saving…" : "Save changes"}</button>}
      </span>
    }>
      {error && <div className="val-neg" style={{ fontSize: "var(--fs-sm)", marginBottom: 12 }}>⚠ {error}</div>}

      <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: 16, maxWidth: 560 }}>
        <Field label="Business name" hint="Shown in the sidebar and in reports.">
          <input style={{ ...input }} value={name} onChange={(e) => setName(e.target.value)} />
        </Field>
        <Field label="Base currency" hint="Used for display and for new records by default.">
          <select style={{ ...input }} value={currency} onChange={(e) => setCurrency(e.target.value as Currency)}>
            {CURRENCIES.map((c) => (
              <option key={c} value={c}>{c} {CURRENCY_SYMBOLS[c]}</option>
            ))}
          </select>
        </Field>
        <Field label="Financial year starts"
          hint={settings.financial_year
            ? `Now in ${settings.financial_year}: ${longDate(settings.financial_year_start)} to ${longDate(settings.financial_year_end)}.`
            : undefined}>
          <select style={{ ...input }} value={fyMonth} onChange={(e) => setFyMonth(Number(e.target.value))}>
            {MONTHS.map((m, i) => <option key={m} value={i + 1}>1 {m}</option>)}
          </select>
        </Field>
        <Field label="GSTIN (optional)" hint="15-character format, e.g. 27AAPFU0939F1ZV.">
          <input style={{ ...input, textTransform: "uppercase" }} value={gstin}
            onChange={(e) => setGstin(e.target.value.toUpperCase())} maxLength={15} placeholder="—" />
        </Field>
      </div>

      <div style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)", marginTop: 20 }}>
        Changing the base currency doesn't recompute history — past records keep their own currency.
      </div>
    </Panel>
  );
}

// ------------------------------------------------------------ Accounts tab --

function AccountsTab() {
  const [accounts, setAccounts] = useState<Account[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [showAdd, setShowAdd] = useState(false);
  const [editing, setEditing] = useState<string | null>(null);
  const [showArchived, setShowArchived] = useState(false);

  async function refresh() {
    try { setAccounts(await getAccounts()); } catch (e) { setError(String(e)); }
  }
  useEffect(() => { refresh(); }, []);

  async function run(action: () => Promise<Account[]>) {
    setError(null);
    try { setAccounts(await action()); } catch (e) { setError(String(e)); }
  }

  const visible = (accounts ?? []).filter((a) => showArchived || !a.archived);
  const archivedCount = (accounts ?? []).filter((a) => a.archived).length;

  return (
    <Panel title="Bank accounts" badge={accounts ? `${visible.length}` : undefined}
      actions={
        <button onClick={() => setShowAdd((s) => !s)} style={{ ...primary, height: 30 }}>
          {showAdd ? "Cancel" : "+ Add account"}
        </button>
      }>
      {error && <div className="val-neg" style={{ fontSize: "var(--fs-sm)", marginBottom: 12 }}>⚠ {error}</div>}

      {showAdd && <AddAccountForm onDone={() => { setShowAdd(false); refresh(); }}
        onError={setError} />}

      {!accounts && !error && <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>Loading…</div>}

      {accounts && visible.length === 0 && (
        <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>
          No accounts yet. Add one above, or they'll be created as records are uploaded.
        </div>
      )}

      {accounts && visible.length > 0 && (
        <div style={{ overflowX: "auto" }}>
          <table className="num" style={{ width: "100%", borderCollapse: "collapse", fontSize: "var(--fs-sm)" }}>
            <thead>
              <tr style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>
                {["Account", "Kind", "Currency", "Opening", "Current", ""].map((h, i) => (
                  <th key={h} style={{ ...cell, fontWeight: 500,
                    textAlign: i >= 3 && i <= 4 ? "right" : "left" }}>{h}</th>
                ))}
              </tr>
            </thead>
            <tbody>
              {visible.map((a) => editing === a.id
                ? <EditRow key={a.id} account={a} onDone={() => { setEditing(null); refresh(); }}
                    onError={setError} />
                : <AccountRow key={a.id} account={a} onEdit={() => setEditing(a.id)}
                    onArchive={() => run(() => archiveAccount(a.id, a.archived))}
                    onDelete={() => { if (confirm(`Delete the account "${a.name}"? This only works for accounts with no records.`))
                      run(() => deleteAccount(a.id)); }}
                    onError={setError} onSaved={refresh} />)}
            </tbody>
          </table>
        </div>
      )}

      {archivedCount > 0 && (
        <button style={{ ...outline, height: 26, marginTop: 14, fontSize: "var(--fs-xs)" }}
          onClick={() => setShowArchived((v) => !v)}>
          {showArchived ? "Hide archived" : `Show ${archivedCount} archived`}
        </button>
      )}
    </Panel>
  );
}

function AccountRow({ account, onEdit, onArchive, onDelete, onError, onSaved }: {
  account: Account; onEdit: () => void; onArchive: () => void; onDelete: () => void;
  onError: (e: string) => void; onSaved: () => void;
}) {
  const [editingBal, setEditingBal] = useState(false);
  const [value, setValue] = useState(String(account.opening_balance));

  async function saveBal() {
    const n = Number(value);
    if (Number.isNaN(n)) { onError("Opening balance must be a number"); return; }
    try {
      await updateOpeningBalance(account.id, { opening_balance: n });
      setEditingBal(false); onSaved();
    } catch (e) { onError(String(e)); }
  }

  const sub = [account.bank_name, account.account_last4 ? `••${account.account_last4}` : null]
    .filter(Boolean).join(" · ");

  return (
    <tr style={{ borderTop: "1px solid var(--border)", opacity: account.archived ? 0.5 : 1 }}>
      <td style={cell}>
        <div style={{ color: "var(--text)", fontFamily: "var(--font-sans)" }}>
          {account.name}{account.archived && " · archived"}
        </div>
        {sub && <div style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>{sub}</div>}
      </td>
      <td style={{ ...cell, fontFamily: "var(--font-sans)", color: "var(--text-2)" }}>
        {KIND_LABEL[account.kind]}
      </td>
      <td style={{ ...cell, fontFamily: "var(--font-sans)", color: "var(--text-2)" }}>
        {account.currency}
      </td>
      <td style={{ ...cell, textAlign: "right" }}>
        {editingBal ? (
          <span style={{ display: "inline-flex", gap: 6 }}>
            <input autoFocus className="mono" value={value} onChange={(e) => setValue(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter") saveBal(); if (e.key === "Escape") setEditingBal(false); }}
              style={{ ...input, width: 110, textAlign: "right", height: 26 }} />
            <button style={{ ...primary, height: 26 }} onClick={saveBal}>Save</button>
          </span>
        ) : (
          <button onClick={() => setEditingBal(true)} className="mono"
            title="Balance before your first record. Click to correct it so the current balance matches your bank."
            style={{ background: "none", border: "none", cursor: "pointer", color: "var(--text)", padding: 0 }}>
            {money(account.opening_balance)}
          </button>
        )}
      </td>
      <td style={{ ...cell, textAlign: "right", color: "var(--text)", fontWeight: 600 }}>
        {money(account.current_balance)}
      </td>
      <td style={{ ...cell, textAlign: "right", whiteSpace: "nowrap" }}>
        <button style={{ ...outline, height: 24, padding: "0 8px", fontSize: "var(--fs-xs)" }}
          onClick={onEdit}>Edit</button>{" "}
        <button style={{ ...outline, height: 24, padding: "0 8px", fontSize: "var(--fs-xs)" }}
          onClick={onArchive}>{account.archived ? "Unarchive" : "Archive"}</button>{" "}
        <button style={{ ...outline, height: 24, padding: "0 8px", fontSize: "var(--fs-xs)",
          color: "var(--neg)", borderColor: "var(--neg-weak)" }} onClick={onDelete}>Delete</button>
      </td>
    </tr>
  );
}

function EditRow({ account, onDone, onError }: {
  account: Account; onDone: () => void; onError: (e: string) => void;
}) {
  const [name, setName] = useState(account.name);
  const [kind, setKind] = useState<AccountKind>(account.kind);
  const [bank, setBank] = useState(account.bank_name ?? "");
  const [last4, setLast4] = useState(account.account_last4 ?? "");
  const [saving, setSaving] = useState(false);

  async function save() {
    setSaving(true);
    try {
      await updateAccount(account.id, {
        name, kind,
        bank_name: bank.trim() === "" ? "" : bank,
        account_last4: last4.trim() === "" ? "" : last4,
      });
      onDone();
    } catch (e) { onError(String(e)); setSaving(false); }
  }

  return (
    <tr style={{ borderTop: "1px solid var(--border)", background: "var(--surface-2)" }}>
      <td style={cell} colSpan={6}>
        <div style={{ display: "grid", gridTemplateColumns: "2fr 1fr 2fr 1fr auto", gap: 10, alignItems: "end" }}>
          <Field label="Account name"><input style={input} value={name}
            onChange={(e) => setName(e.target.value)} /></Field>
          <Field label="Kind">
            <select style={input} value={kind} onChange={(e) => setKind(e.target.value as AccountKind)}>
              {KINDS.map((k) => <option key={k} value={k}>{KIND_LABEL[k]}</option>)}
            </select>
          </Field>
          <Field label="Bank (optional)"><input style={input} value={bank}
            onChange={(e) => setBank(e.target.value)} placeholder="e.g. HDFC Bank" /></Field>
          <Field label="Last 4 (optional)"><input style={input} value={last4}
            onChange={(e) => setLast4(e.target.value)} maxLength={4} placeholder="1234" /></Field>
          <div style={{ display: "flex", gap: 6 }}>
            <button style={{ ...outline, height: 32 }} onClick={onDone}>Cancel</button>
            <button style={{ ...primary, height: 32 }} onClick={save} disabled={saving}>
              {saving ? "Saving…" : "Save"}</button>
          </div>
        </div>
      </td>
    </tr>
  );
}

function AddAccountForm({ onDone, onError }: { onDone: () => void; onError: (e: string) => void }) {
  const { settings } = useSettings();
  const [name, setName] = useState("");
  const [kind, setKind] = useState<AccountKind>("current");
  const [bank, setBank] = useState("");
  const [last4, setLast4] = useState("");
  const [currency, setCurrency] = useState<Currency>(settings.base_currency as Currency);
  const [opening, setOpening] = useState("0");
  const [saving, setSaving] = useState(false);

  async function submit() {
    if (!name.trim()) { onError("Account name is required"); return; }
    const n = Number(opening);
    if (Number.isNaN(n)) { onError("Opening balance must be a number"); return; }
    setSaving(true);
    try {
      await createAccount({
        name: name.trim(), currency, kind,
        bank_name: bank.trim() || null,
        account_last4: last4.trim() || null,
        opening_balance: n,
      });
      onDone();
    } catch (e) { onError(String(e)); setSaving(false); }
  }

  return (
    <div style={{ display: "grid", gridTemplateColumns: "2fr 1fr 2fr 1fr 1fr 1fr auto", gap: 10,
      alignItems: "end", padding: 14, marginBottom: 14, background: "var(--surface-sunken)",
      borderRadius: "var(--radius-sm)", border: "1px solid var(--border)" }}>
      <Field label="Account name"><input style={input} value={name}
        onChange={(e) => setName(e.target.value)} placeholder="HDFC Current" /></Field>
      <Field label="Kind">
        <select style={input} value={kind} onChange={(e) => setKind(e.target.value as AccountKind)}>
          {KINDS.map((k) => <option key={k} value={k}>{KIND_LABEL[k]}</option>)}
        </select>
      </Field>
      <Field label="Bank (optional)"><input style={input} value={bank}
        onChange={(e) => setBank(e.target.value)} placeholder="HDFC Bank" /></Field>
      <Field label="Last 4"><input style={input} value={last4}
        onChange={(e) => setLast4(e.target.value)} maxLength={4} placeholder="1234" /></Field>
      <Field label="Currency">
        <select style={input} value={currency} onChange={(e) => setCurrency(e.target.value as Currency)}>
          {CURRENCIES.map((c) => <option key={c} value={c}>{c}</option>)}
        </select>
      </Field>
      <Field label="Opening">
        <input style={{ ...input, textAlign: "right" }} className="mono" value={opening}
          onChange={(e) => setOpening(e.target.value)} />
      </Field>
      <button style={{ ...primary, height: 32 }} onClick={submit} disabled={saving}>
        {saving ? "Adding…" : "Add"}</button>
    </div>
  );
}

function Field({ label, hint, children }: { label: string; hint?: string; children: React.ReactNode }) {
  return (
    <label style={{ display: "flex", flexDirection: "column", gap: 4, minWidth: 0 }}>
      <span style={{ fontSize: "var(--fs-xs)", color: "var(--text-3)" }}>{label}</span>
      {children}
      {hint && <span style={{ fontSize: "var(--fs-micro)", color: "var(--text-3)" }}>{hint}</span>}
    </label>
  );
}
