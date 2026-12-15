import { useCallback, useEffect, useState } from "react";
import Panel from "../components/Panel";
import { outline } from "../components/forms";
import { money } from "../lib/format";
import {
  analyzeAlert, getAlerts, scanAlerts, setAlertStatus,
  type Alert, type AlertSeverity, type AlertStatus,
} from "../lib/api";

const RULE: Record<string, string> = {
  duplicate_payment: "Duplicate", unusual_amount: "Unusual amount", cash_payment: "Cash limit",
  tds_missing: "TDS", gst_mismatch: "GST", new_party_large: "New party", large_credit_new_party: "New party",
  extreme_amount: "Extreme amount", missing_party: "No party",
  future_dated: "Future date",
};
const SEVERITY: Record<AlertSeverity, { label: string; fg: string; bg: string }> = {
  high: { label: "HIGH", fg: "var(--neg)", bg: "var(--neg-weak)" },
  medium: { label: "MEDIUM", fg: "var(--warn)", bg: "var(--warn-weak)" },
  low: { label: "LOW", fg: "var(--text-2)", bg: "var(--surface-2)" },
};
const TABS: { status: AlertStatus; label: string }[] = [
  { status: "open", label: "Open" }, { status: "acknowledged", label: "Acknowledged" },
  { status: "dismissed", label: "Dismissed" },
];
const small = { ...outline, height: 24, padding: "0 9px", fontSize: "var(--fs-xs)" };

export default function AlertsPage({ onChange }: { onChange: () => void }) {
  const [alerts, setAlerts] = useState<Alert[] | null>(null);
  const [tab, setTab] = useState<AlertStatus>("open");
  const [error, setError] = useState<string | null>(null);
  const [note, setNote] = useState<string | null>(null);

  const load = useCallback(() => {
    getAlerts().then(setAlerts).catch((e) => setError(String(e)));
    onChange();
  }, [onChange]);
  useEffect(load, [load]);

  // The LLM finishes its analyses after the alert exists; keep looking while any is running.
  const analysing = alerts?.some((a) => a.analysis_status === "pending") ?? false;
  useEffect(() => {
    if (!analysing) return;
    const t = setInterval(load, 4000);
    return () => clearInterval(t);
  }, [analysing, load]);

  async function run(action: () => Promise<unknown>) {
    setError(null);
    try { await action(); load(); } catch (e) { setError(String(e)); }
  }

  async function scanEverything() {
    setNote(null);
    await run(async () => {
      const { new_alerts } = await scanAlerts(true);
      setNote(new_alerts ? `${new_alerts} new alert${new_alerts > 1 ? "s" : ""} found.` : "Nothing new found.");
    });
  }

  const shown = (alerts ?? []).filter((a) => a.status === tab);
  const count = (s: AlertStatus) => (alerts ?? []).filter((a) => a.status === s).length;

  return (
    <div style={{ maxWidth: 1000, margin: "0 auto", display: "flex", flexDirection: "column", gap: 16 }}>
      {error && <div className="val-neg" style={{ fontSize: "var(--fs-sm)" }}>⚠ {error}</div>}
      <Panel title="Alerts" badge={alerts ? `${count("open")} open` : undefined}
        actions={
          <span style={{ display: "flex", alignItems: "center", gap: 10, marginLeft: "auto" }}>
            {note && <span style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>{note}</span>}
            <button style={small} onClick={scanEverything}
              title="Check every record again. Alerts you already have are kept.">Scan all records</button>
          </span>
        }>
        <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)", marginBottom: 12 }}>
          Every new record is checked by fixed rules (duplicates, unusual amounts, cash limit, TDS, GST).
          Send an alert to KuberAI and it will investigate it: it reads your balances, dashboard figures
          and invoices, and can query the ledger. It explains what the rules found; it never decides what
          gets flagged.
        </div>
        <div style={{ display: "flex", gap: 6, marginBottom: 12 }}>
          {TABS.map((t) => (
            <button key={t.status} onClick={() => setTab(t.status)} style={{
              ...small, background: tab === t.status ? "var(--accent-weak)" : "transparent",
              color: tab === t.status ? "var(--accent-hover)" : "var(--text-2)",
              borderColor: tab === t.status ? "var(--accent)" : "var(--border-strong)",
            }}>{t.label} · {count(t.status)}</button>
          ))}
        </div>

        {alerts && shown.length === 0 && (
          <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>
            {tab === "open" ? "No open alerts. New records are checked as they arrive." : "Nothing here."}
          </div>
        )}
        <div style={{ display: "flex", flexDirection: "column", gap: 10 }}>
          {shown.map((a) => <AlertCard key={a.id} a={a} run={run} />)}
        </div>
      </Panel>
    </div>
  );
}

function AlertCard({ a, run }: { a: Alert; run: (f: () => Promise<unknown>) => void }) {
  const sev = SEVERITY[a.severity];
  const credit = a.direction === "credit";
  return (
    <div style={{ border: "1px solid var(--border)", borderRadius: "var(--radius-sm)", padding: "12px 14px" }}>
      <div style={{ display: "flex", alignItems: "flex-start", gap: 10 }}>
        <span className="mono" style={{ fontSize: "var(--fs-micro)", fontWeight: 700, padding: "3px 7px",
          borderRadius: 4, background: sev.bg, color: sev.fg, flexShrink: 0, marginTop: 1 }}>{sev.label}</span>
        <div style={{ flex: 1, minWidth: 0 }}>
          <div style={{ fontSize: "var(--fs-md)", fontWeight: 600 }}>{a.title}</div>
          <div style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)", marginTop: 3 }}>
            {RULE[a.rule] ?? a.rule} · {a.date} · {a.party ?? "no party"} · {a.account} ·{" "}
            <span style={{ color: credit ? "var(--pos)" : "var(--neg)" }}>
              {credit ? "▲ credit " : "▼ debit "}{money(a.amount)}
            </span>
          </div>
        </div>
        <div style={{ display: "flex", gap: 6, flexShrink: 0 }}>
          {a.status === "open" ? (
            <>
              <button style={small} onClick={() => run(() => setAlertStatus(a.id, "acknowledged"))}>Acknowledge</button>
              <button style={small} onClick={() => run(() => setAlertStatus(a.id, "dismissed"))}>Dismiss</button>
            </>
          ) : (
            <button style={small} onClick={() => run(() => setAlertStatus(a.id, "open"))}>Reopen</button>
          )}
        </div>
      </div>

      <div style={{ marginTop: 10 }}>
        {a.analysis_status === "pending" && (
          <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>
            KuberAI is investigating this alert. It can take a minute…
          </div>
        )}
        {a.analysis_status === "done" && a.analysis && (
          <div style={{ background: "var(--surface-2)", borderRadius: "var(--radius-sm)", padding: "9px 12px",
            fontSize: "var(--fs-sm)", color: "var(--text-2)", whiteSpace: "pre-wrap" }}>
            <div style={{ fontSize: "var(--fs-micro)", color: "var(--text-3)", marginBottom: 4,
              letterSpacing: "0.04em" }}>KUBERAI REVIEW</div>
            {a.analysis}
          </div>
        )}
        {a.analysis_status !== "pending" && (
          <button style={{ ...small, marginTop: a.analysis_status === "done" ? 8 : 0 }}
            onClick={() => run(() => analyzeAlert(a.id))}>
            {a.analysis_status === "failed" ? "Review failed. Send again"
              : a.analysis_status === "done" ? "Send again" : "Send to KuberAI"}
          </button>
        )}
      </div>
    </div>
  );
}
