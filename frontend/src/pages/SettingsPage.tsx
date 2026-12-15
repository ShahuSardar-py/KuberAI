import { useEffect, useState } from "react";
import Panel from "../components/Panel";
import { company } from "../data/mock";
import { money } from "../lib/format";
import {
  type Account, getAccounts, createAccount, updateOpeningBalance,
} from "../lib/api";

type Tab = "accounts" | "business";

export default function SettingsPage() {
  const [tab, setTab] = useState<Tab>("accounts");

  return (
    <div style={{ maxWidth: 860, margin: "0 auto", display: "flex", flexDirection: "column", gap: 16 }}>
      <div style={{ display: "flex", gap: 4, borderBottom: "1px solid var(--border)" }}>
        {([["accounts", "Accounts"], ["business", "Business"]] as [Tab, string][]).map(([t, label]) => (
          <button key={t} onClick={() => setTab(t)} style={{
            padding: "10px 14px", border: "none", background: "transparent", cursor: "pointer",
            fontSize: "var(--fs-md)", fontWeight: 600,
            color: tab === t ? "var(--accent-hover)" : "var(--text-3)",
            borderBottom: tab === t ? "2px solid var(--accent)" : "2px solid transparent",
            marginBottom: -1,
          }}>{label}</button>
        ))}
      </div>

      {tab === "accounts" && <AccountsTab />}
      {tab === "business" && <BusinessTab />}
    </div>
  );
}

function AccountsTab() {
  const [accounts, setAccounts] = useState<Account[] | null>(null);
  const [error, setError] = useState<string | null>(null);
  const [showAdd, setShowAdd] = useState(false);

  const refresh = () => getAccounts().then(setAccounts).catch((e) => setError(String(e)));
  useEffect(() => { refresh(); }, []);

  return (
    <Panel
      title="Accounts"
      badge={accounts ? `${accounts.length}` : undefined}
      actions={
        <button onClick={() => setShowAdd((s) => !s)} className="mono" style={{
          fontSize: "var(--fs-xs)", fontWeight: 600, color: "var(--on-accent)", background: "var(--accent)",
          border: "none", borderRadius: "var(--radius-sm)", padding: "6px 12px", cursor: "pointer",
        }}>{showAdd ? "Cancel" : "+ Add account"}</button>
      }
    >
      {error && <div className="val-neg" style={{ fontSize: "var(--fs-sm)", marginBottom: 12 }}>⚠ {error}</div>}

      {showAdd && (
        <AddAccountForm onDone={() => { setShowAdd(false); refresh(); }} onError={setError} />
      )}

      {!accounts && !error && <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>Loading…</div>}

      {accounts && accounts.length === 0 && (
        <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>
          No accounts yet — they're created automatically from uploaded records, or add one above.
        </div>
      )}

      {accounts && accounts.length > 0 && (
        <table className="num" style={{ width: "100%", borderCollapse: "collapse", fontSize: "var(--fs-sm)" }}>
          <thead>
            <tr style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>
              {["Account", "Currency", "Opening balance", "Current balance", "Updated"].map((h) => (
                <th key={h} style={{
                  textAlign: h.includes("balance") ? "right" : "left",
                  padding: "0 12px 8px 0", fontWeight: 500,
                }}>{h}</th>
              ))}
            </tr>
          </thead>
          <tbody>
            {accounts.map((a) => (
              <AccountRow key={a.id} account={a} onSaved={refresh} onError={setError} />
            ))}
          </tbody>
        </table>
      )}
    </Panel>
  );
}

function AccountRow({ account, onSaved, onError }: {
  account: Account; onSaved: () => void; onError: (e: string) => void;
}) {
  const [editing, setEditing] = useState(false);
  const [value, setValue] = useState(String(account.opening_balance));
  const [saving, setSaving] = useState(false);

  const save = async () => {
    const n = Number(value);
    if (Number.isNaN(n)) { onError("Opening balance must be a number"); return; }
    setSaving(true);
    try {
      await updateOpeningBalance(account.id, { opening_balance: n });
      setEditing(false);
      onSaved();
    } catch (e) {
      onError(String(e));
    } finally {
      setSaving(false);
    }
  };

  return (
    <tr style={{ borderTop: "1px solid var(--border)" }}>
      <td style={{ padding: "8px 12px 8px 0", color: "var(--text)", fontFamily: "var(--font-sans)" }}>{account.name}</td>
      <td style={{ padding: "8px 12px 8px 0", color: "var(--text-2)", fontFamily: "var(--font-sans)" }}>{account.currency}</td>
      <td style={{ padding: "8px 0", textAlign: "right" }}>
        {editing ? (
          <span style={{ display: "inline-flex", gap: 6, alignItems: "center" }}>
            <input
              autoFocus
              className="mono"
              value={value}
              onChange={(e) => setValue(e.target.value)}
              onKeyDown={(e) => { if (e.key === "Enter") save(); if (e.key === "Escape") setEditing(false); }}
              style={{
                width: 110, textAlign: "right", background: "var(--surface-sunken)",
                border: "1px solid var(--accent)", borderRadius: "var(--radius-sm)",
                padding: "3px 6px", fontSize: "var(--fs-sm)", color: "var(--text)",
              }}
            />
            <button onClick={save} disabled={saving} className="mono" style={{
              fontSize: "var(--fs-xs)", color: "var(--on-accent)", background: "var(--accent)",
              border: "none", borderRadius: 4, padding: "3px 8px", cursor: "pointer",
            }}>{saving ? "…" : "Save"}</button>
          </span>
        ) : (
          <button onClick={() => setEditing(true)} style={{
            background: "none", border: "none", cursor: "pointer", color: "var(--text)",
            fontFamily: "var(--font-mono)", padding: 0,
          }} title="Balance before your first record. Click to correct it so the current balance matches your bank.">
            {money(account.opening_balance)}
          </button>
        )}
      </td>
      <td style={{ padding: "8px 0", textAlign: "right", color: "var(--text)", fontWeight: 600 }}>
        {money(account.current_balance)}
      </td>
      <td style={{ padding: "8px 0 8px 12px", color: "var(--text-3)" }}>
        {account.balance_updated_at ? new Date(account.balance_updated_at).toLocaleDateString() : "—"}
      </td>
    </tr>
  );
}

function AddAccountForm({ onDone, onError }: { onDone: () => void; onError: (e: string) => void }) {
  const [name, setName] = useState("");
  const [currency, setCurrency] = useState("INR");
  const [opening, setOpening] = useState("0");
  const [saving, setSaving] = useState(false);

  const submit = async () => {
    if (!name.trim()) { onError("Account name is required"); return; }
    const n = Number(opening);
    if (Number.isNaN(n)) { onError("Opening balance must be a number"); return; }
    setSaving(true);
    try {
      await createAccount({ name: name.trim(), currency, opening_balance: n });
      onDone();
    } catch (e) {
      onError(String(e));
    } finally {
      setSaving(false);
    }
  };

  const inputStyle = {
    background: "var(--surface-sunken)", border: "1px solid var(--border)",
    borderRadius: "var(--radius-sm)", padding: "7px 10px", fontSize: "var(--fs-sm)", color: "var(--text)",
  };

  return (
    <div style={{
      display: "flex", gap: 10, alignItems: "end", padding: 14, marginBottom: 14,
      background: "var(--surface-sunken)", borderRadius: "var(--radius-sm)", border: "1px solid var(--border)",
    }}>
      <Field label="Account name"><input style={{ ...inputStyle, width: 200, fontFamily: "var(--font-sans)" }} value={name} onChange={(e) => setName(e.target.value)} placeholder="e.g. HDFC Current" /></Field>
      <Field label="Currency"><input style={{ ...inputStyle, width: 70 }} className="mono" value={currency} onChange={(e) => setCurrency(e.target.value.toUpperCase())} maxLength={3} /></Field>
      <Field label="Opening balance"><input style={{ ...inputStyle, width: 130, textAlign: "right" }} className="mono" value={opening} onChange={(e) => setOpening(e.target.value)} /></Field>
      <button onClick={submit} disabled={saving} className="mono" style={{
        fontSize: "var(--fs-sm)", fontWeight: 600, color: "var(--on-accent)", background: "var(--accent)",
        border: "none", borderRadius: "var(--radius-sm)", padding: "8px 16px", cursor: "pointer",
      }}>{saving ? "Adding…" : "Add"}</button>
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

function BusinessTab() {
  return (
    <Panel title="Business">
      <div style={{ display: "flex", flexDirection: "column", gap: 14, maxWidth: 420 }}>
        <div style={{ fontSize: "var(--fs-sm)", color: "var(--text-3)" }}>
          Not yet connected to the backend — shown for reference only.
        </div>
        <ReadOnlyField label="Company name" value={company.name} />
        <ReadOnlyField label="Reporting period" value={company.period} />
      </div>
    </Panel>
  );
}

function ReadOnlyField({ label, value }: { label: string; value: string }) {
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 4 }}>
      <span style={{ fontSize: "var(--fs-xs)", color: "var(--text-3)" }}>{label}</span>
      <div style={{
        padding: "8px 10px", background: "var(--surface-sunken)", borderRadius: "var(--radius-sm)",
        border: "1px solid var(--border)", color: "var(--text-2)", fontFamily: "var(--font-sans)",
        fontSize: "var(--fs-sm)",
      }}>{value}</div>
    </div>
  );
}
