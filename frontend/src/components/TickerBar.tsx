import { arrow, dirOf, pct } from "../lib/format";
import { kpis } from "../data/mock";
import { moneyCompact } from "../lib/format";

interface Item { label: string; value: string; delta?: number; invert?: boolean; }

// Bloomberg-style summary strip. Mono figures, signed deltas with arrows.
export default function TickerBar() {
  const items: Item[] = [
    { label: "CASH", value: moneyCompact(kpis.cash), delta: kpis.cashDeltaPct },
    { label: "BURN/MO", value: moneyCompact(kpis.burn), delta: kpis.burnDeltaPct, invert: true },
    { label: "RUNWAY", value: `${kpis.runwayMonths.toFixed(1)} mo` },
    { label: "MRR", value: moneyCompact(kpis.mrr), delta: kpis.mrrDeltaPct },
    { label: "AR", value: moneyCompact(kpis.ar) },
    { label: "AP", value: moneyCompact(kpis.ap) },
  ];
  return (
    <div className="mono" style={{
      display: "flex", gap: 0, alignItems: "stretch", overflowX: "auto",
      borderTop: "1px solid var(--border)", borderBottom: "1px solid var(--border)",
      background: "var(--surface)", fontSize: "var(--fs-sm)",
    }}>
      {items.map((it) => {
        const good = it.delta == null ? false : it.invert ? it.delta < 0 : it.delta > 0;
        const cls = it.delta == null || it.delta === 0 ? "" : good ? "val-pos" : "val-neg";
        return (
          <div key={it.label} style={{ display: "flex", alignItems: "center", gap: 8,
            padding: "7px 16px", borderRight: "1px solid var(--border)", whiteSpace: "nowrap" }}>
            <span style={{ color: "var(--text-3)", fontSize: "var(--fs-xs)" }}>{it.label}</span>
            <span style={{ color: "var(--text)", fontWeight: 600 }}>{it.value}</span>
            {it.delta != null && it.delta !== 0 && (
              <span className={cls}>{arrow[dirOf(it.delta)]} {pct(Math.abs(it.delta))}</span>
            )}
          </div>
        );
      })}
    </div>
  );
}
