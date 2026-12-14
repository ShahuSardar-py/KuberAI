import { useEffect, useState } from "react";
import Panel from "../components/Panel";
import KpiCard, { type Kpi } from "../components/KpiCard";
import CashflowChart from "../charts/CashflowChart";
import SpendByCategory from "../panels/SpendByCategory";
import ReceivablesAging from "../panels/ReceivablesAging";
import AlertsInsights from "../panels/AlertsInsights";
import PanelSpinner from "../panels/PanelSpinner";
import AgentWidget from "../panels/AgentWidget";
import { WIDGETS_CHANGED_EVENT } from "../components/CommandBar";
import {
  getDashboardMetrics, getDashboardWidgets, suggestDashboardWidget,
  type DashboardMetrics, type DashboardWidget,
} from "../lib/api";
import { money, moneyCompact, pct } from "../lib/format";

function buildKpis(k: DashboardMetrics["kpis"]): Kpi[] {
  const burnDeltaPct = k.burn_last_month !== 0
    ? ((k.burn_this_month - k.burn_last_month) / Math.abs(k.burn_last_month)) * 100
    : null;

  return [
    {
      label: "Cash position", value: money(k.cash_position),
      sub: "net paid flow to date", // no opening balance yet — see KpiSet docstring
    },
    {
      label: "Monthly burn", value: money(k.burn_this_month),
      sub: burnDeltaPct == null ? "no prior month to compare"
        : `${burnDeltaPct > 0 ? "▲" : "▼"} ${pct(Math.abs(burnDeltaPct))} vs last month`,
      tone: burnDeltaPct == null ? undefined : burnDeltaPct > 0 ? "neg" : "pos",
    },
    {
      label: "Runway",
      value: k.runway_months != null ? `${k.runway_months} months` : "Not burning",
      sub: k.runway_months != null ? "at this month's burn rate" : "inflow exceeded outflow this month",
      tone: k.runway_months == null ? "pos" : undefined,
    },
    {
      label: "Receivables outstanding", value: money(k.receivables_outstanding),
      sub: `${moneyCompact(k.payables_outstanding)} payables due`,
    },
  ];
}

function formatAsOf(iso: string): string {
  const d = new Date(iso);
  return d.toLocaleString(undefined, { month: "short", day: "numeric", hour: "2-digit", minute: "2-digit" });
}

export default function HomePage() {
  const [data, setData] = useState<DashboardMetrics | null>(null);
  const [widgets, setWidgets] = useState<DashboardWidget[]>([]);
  const [error, setError] = useState<string | null>(null);
  const [suggesting, setSuggesting] = useState(false);
  const [suggestMsg, setSuggestMsg] = useState<string | null>(null);

  const refreshWidgets = () => getDashboardWidgets().then(setWidgets).catch(() => {});

  useEffect(() => {
    getDashboardMetrics().then(setData).catch((e) => setError(String(e)));
    refreshWidgets(); // non-fatal: fixed panels still work without this
    window.addEventListener(WIDGETS_CHANGED_EVENT, refreshWidgets);
    return () => window.removeEventListener(WIDGETS_CHANGED_EVENT, refreshWidgets);
  }, []);

  async function handleSuggest() {
    setSuggesting(true);
    setSuggestMsg(null);
    try {
      const { message } = await suggestDashboardWidget(null);
      setSuggestMsg(message);
      await refreshWidgets();
    } catch (e) {
      setSuggestMsg(String(e));
    } finally {
      setSuggesting(false);
    }
  }

  if (error) {
    return (
      <div className="val-neg" style={{ maxWidth: 1480, margin: "0 auto", fontSize: "var(--fs-sm)" }}>
        ⚠ Couldn't load dashboard metrics: {error}
      </div>
    );
  }

  if (!data) {
    return <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>Loading dashboard…</div>;
  }

  const hasAnyData = data.cashflow_trend.months.some((m) => m.inflow || m.outflow);
  // Chart expects ₹ lakh units; metrics come back in plain rupees.
  const cashflowPoints = data.cashflow_trend.months.map((m) => ({
    month: m.month, inflow: m.inflow / 1e5, outflow: m.outflow / 1e5,
  }));

  return (
    <div style={{ maxWidth: 1480, margin: "0 auto", display: "flex", flexDirection: "column", gap: 20 }}>
      <div style={{ display: "flex", justifyContent: "flex-end", alignItems: "center", gap: 14 }}>
        {suggestMsg && (
          <span className="mono" style={{ fontSize: "var(--fs-xs)", color: "var(--text-3)" }}>{suggestMsg}</span>
        )}
        <button onClick={handleSuggest} disabled={suggesting} className="mono" style={{
          fontSize: "var(--fs-xs)", color: "var(--accent)", background: "transparent",
          border: "1px solid var(--accent)", borderRadius: 4, padding: "5px 10px", cursor: "pointer",
        }}>
          {suggesting ? "Suggesting…" : "Suggest panels"}
        </button>
        <span className="mono" style={{ fontSize: "var(--fs-xs)", color: "var(--text-3)" }}>
          as of {formatAsOf(data.computed_at)}
        </span>
      </div>

      {!hasAnyData && (
        <div style={{ padding: "14px 18px", background: "var(--surface-2)", border: "1px solid var(--border)",
          borderRadius: "var(--radius)", color: "var(--text-2)", fontSize: "var(--fs-sm)" }}>
          No transactions ingested yet — head to <strong>Ingestion</strong> to upload your first file. The numbers
          below will fill in once there's data to compute them from.
        </div>
      )}

      <div style={{ display: "grid", gap: 20, gridTemplateColumns: "repeat(4, 1fr)" }}>
        {buildKpis(data.kpis).map((k) => <KpiCard key={k.label} k={k} />)}
      </div>

      <div style={{ display: "grid", gap: 20, gridTemplateColumns: "minmax(0, 2.1fr) minmax(0, 1fr)" }}>
        <Panel title="Cashflow (12-month trend)">
          <CashflowChart points={cashflowPoints} />
        </Panel>
        <Panel title="Spend by Category (this month)">
          <SpendByCategory categories={data.spend_by_category.categories} />
        </Panel>
      </div>

      <div style={{ display: "grid", gap: 20, gridTemplateColumns: "repeat(3, 1fr)" }}>
        <Panel title="Receivables Aging"><ReceivablesAging rows={data.receivables_aging.rows} /></Panel>
        <Panel title="Alerts & Insights"><AlertsInsights /></Panel>
        <Panel title="Panel Spinner" badge="AI Agent"><PanelSpinner onPinned={setWidgets} /></Panel>
      </div>

      {widgets.length > 0 && (
        <div style={{ display: "grid", gap: 20, gridTemplateColumns: "repeat(3, 1fr)" }}>
          {widgets.map((w) => (
            <AgentWidget key={w.id} widget={w}
              onDismissed={(id) => setWidgets((ws) => ws.filter((x) => x.id !== id))} />
          ))}
        </div>
      )}
    </div>
  );
}
