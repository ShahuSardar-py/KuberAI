import { useEffect, useState } from "react";
import Sidebar from "./components/Sidebar";
import TopBar from "./components/TopBar";
import CommandBar from "./components/CommandBar";
import Panel from "./components/Panel";
import KpiCard from "./components/KpiCard";
import CashflowChart from "./charts/CashflowChart";
import SpendByCategory from "./panels/SpendByCategory";
import ReceivablesAging from "./panels/ReceivablesAging";
import AlertsInsights from "./panels/AlertsInsights";
import AgentCard from "./panels/AgentCard";
import StatusBar from "./StatusBar";
import { kpis, cashflow } from "./data/mock";

export default function App() {
  const [cmd, setCmd] = useState(false);

  useEffect(() => {
    const onKey = (e: KeyboardEvent) => {
      if ((e.metaKey || e.ctrlKey) && e.key.toLowerCase() === "k") {
        e.preventDefault();
        setCmd((c) => !c);
      }
    };
    window.addEventListener("keydown", onKey);
    return () => window.removeEventListener("keydown", onKey);
  }, []);

  return (
    <div style={{ height: "100%", display: "flex", background: "var(--bg)" }}>
      <Sidebar />

      <div style={{ flex: 1, display: "flex", flexDirection: "column", minWidth: 0 }}>
        <TopBar onOpenCmd={() => setCmd(true)} />

        <main style={{ flex: 1, overflow: "auto", padding: "22px 24px" }}>
          <div style={{ maxWidth: 1480, margin: "0 auto", display: "flex", flexDirection: "column", gap: 20 }}>

            {/* KPI row */}
            <div style={{ display: "grid", gap: 20, gridTemplateColumns: "repeat(4, 1fr)" }}>
              {kpis.map((k) => <KpiCard key={k.label} k={k} />)}
            </div>

            {/* cashflow + spend */}
            <div style={{ display: "grid", gap: 20, gridTemplateColumns: "minmax(0, 2.1fr) minmax(0, 1fr)" }}>
              <Panel title="Cashflow (12M Trend & Forecast)">
                <CashflowChart points={cashflow.points} forecastFrom={cashflow.forecastFrom} />
              </Panel>
              <Panel title="Spend by Category (Q2–Q3)">
                <SpendByCategory />
              </Panel>
            </div>

            {/* three-up bottom row */}
            <div style={{ display: "grid", gap: 20, gridTemplateColumns: "repeat(3, 1fr)" }}>
              <Panel title="Receivables Aging"><ReceivablesAging /></Panel>
              <Panel title="Alerts & Insights"><AlertsInsights /></Panel>
              <Panel title="Added by agent" badge="AI Agent"><AgentCard /></Panel>
            </div>
          </div>
        </main>

        <StatusBar />
      </div>

      <CommandBar open={cmd} onClose={() => setCmd(false)} />
    </div>
  );
}
