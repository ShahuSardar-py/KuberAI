import Panel from "../components/Panel";
import KpiCard from "../components/KpiCard";
import CashflowChart from "../charts/CashflowChart";
import SpendByCategory from "../panels/SpendByCategory";
import ReceivablesAging from "../panels/ReceivablesAging";
import AlertsInsights from "../panels/AlertsInsights";
import AgentCard from "../panels/AgentCard";
import { kpis, cashflow } from "../data/mock";

export default function HomePage() {
  return (
    <div style={{ maxWidth: 1480, margin: "0 auto", display: "flex", flexDirection: "column", gap: 20 }}>
      <div style={{ display: "grid", gap: 20, gridTemplateColumns: "repeat(4, 1fr)" }}>
        {kpis.map((k) => <KpiCard key={k.label} k={k} />)}
      </div>

      <div style={{ display: "grid", gap: 20, gridTemplateColumns: "minmax(0, 2.1fr) minmax(0, 1fr)" }}>
        <Panel title="Cashflow (12M Trend & Forecast)">
          <CashflowChart points={cashflow.points} forecastFrom={cashflow.forecastFrom} />
        </Panel>
        <Panel title="Spend by Category (Q2–Q3)">
          <SpendByCategory />
        </Panel>
      </div>

      <div style={{ display: "grid", gap: 20, gridTemplateColumns: "repeat(3, 1fr)" }}>
        <Panel title="Receivables Aging"><ReceivablesAging /></Panel>
        <Panel title="Alerts & Insights"><AlertsInsights /></Panel>
        <Panel title="Added by agent" badge="AI Agent"><AgentCard /></Panel>
      </div>
    </div>
  );
}
