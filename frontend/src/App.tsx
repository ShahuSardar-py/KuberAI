import { useEffect, useState } from "react";
import TopBar from "./components/TopBar";
import TickerBar from "./components/TickerBar";
import CommandBar from "./components/CommandBar";
import Panel from "./components/Panel";
import KpiTile from "./components/KpiTile";
import AreaChart from "./charts/AreaChart";
import CategoryBars from "./charts/CategoryBars";
import RecordsTable from "./panels/RecordsTable";
import StatusBar from "./StatusBar";
import { kpis, cashSeries, spendByCategory } from "./data/mock";
import { money } from "./lib/format";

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
    <div style={{ height: "100%", display: "flex", flexDirection: "column" }}>
      <TopBar onOpenCmd={() => setCmd(true)} />
      <TickerBar />

      <main style={{ flex: 1, overflow: "auto", padding: "var(--sp-4)" }}>
        <div style={{ display: "grid", gap: "var(--sp-4)",
          gridTemplateColumns: "repeat(12, 1fr)", maxWidth: 1600, margin: "0 auto" }}>

          <div style={{ gridColumn: "span 8" }}>
            <Panel title="Cash position" sub="90-day balance">
              <div style={{ display: "flex", alignItems: "baseline", gap: 12, marginBottom: 8 }}>
                <span className="num" style={{ fontSize: "var(--fs-hero)", fontWeight: 600 }}>{money(kpis.cash)}</span>
                <span className="num val-pos" style={{ fontSize: "var(--fs-md)" }}>▲ {kpis.cashDeltaPct}%</span>
              </div>
              <AreaChart data={cashSeries} />
            </Panel>
          </div>

          <div style={{ gridColumn: "span 4" }}>
            <Panel title="Runway" sub="at current burn">
              <div style={{ display: "grid", gridTemplateColumns: "1fr 1fr", gap: "var(--sp-3)" }}>
                <KpiTile label="Runway" value={`${kpis.runwayMonths.toFixed(1)} mo`} hint="to zero cash" />
                <KpiTile label="Net burn / mo" value={money(kpis.burn)} deltaPct={kpis.burnDeltaPct} invert />
                <KpiTile label="MRR" value={money(kpis.mrr)} deltaPct={kpis.mrrDeltaPct} />
                <KpiTile label="Receivables" value={money(kpis.ar)} hint="AR outstanding" />
              </div>
            </Panel>
          </div>

          <div style={{ gridColumn: "span 7" }}>
            <Panel title="Spend by category" sub="this month vs last"
              actions={<span className="mono" style={{ fontSize: "var(--fs-xs)", color: "var(--warn)" }}>1 new category</span>}>
              <CategoryBars data={spendByCategory} />
            </Panel>
          </div>

          <div style={{ gridColumn: "span 5" }}>
            <Panel title="Records" sub="recent" actions={<span className="kbd">6</span>}>
              <RecordsTable />
            </Panel>
          </div>
        </div>
      </main>

      <StatusBar />
      <CommandBar open={cmd} onClose={() => setCmd(false)} />
    </div>
  );
}
