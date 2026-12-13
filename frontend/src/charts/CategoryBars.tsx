import { useState } from "react";
import type { SpendCat } from "../data/mock";
import { money, pct } from "../lib/format";

const CAT = ["var(--cat-1)", "var(--cat-2)", "var(--cat-3)", "var(--cat-4)", "var(--cat-5)"];

// Horizontal bars, categorical hue per row (chart-only palette — no green/red/
// emerald). Direct value labels satisfy the light-mode contrast relief rule.
export default function CategoryBars({ data }: { data: SpendCat[] }) {
  const [hover, setHover] = useState<number | null>(null);
  const max = Math.max(...data.map((d) => d.amount));

  return (
    <div style={{ display: "flex", flexDirection: "column", gap: "var(--sp-3)" }}>
      {data.map((d, i) => (
        <div key={d.name} onMouseEnter={() => setHover(i)} onMouseLeave={() => setHover(null)}
          style={{ display: "grid", gridTemplateColumns: "120px 1fr auto", gap: "var(--sp-3)", alignItems: "center" }}>
          <div style={{ display: "flex", alignItems: "center", gap: 6, minWidth: 0 }}>
            <span style={{ fontSize: "var(--fs-sm)", color: "var(--text-2)", whiteSpace: "nowrap",
              overflow: "hidden", textOverflow: "ellipsis" }}>{d.name}</span>
            {d.isNew && (
              <span className="mono" title="New spend category detected"
                style={{ fontSize: "var(--fs-micro)", color: "var(--warn)", border: "1px solid var(--warn)",
                  borderRadius: 3, padding: "0 4px", lineHeight: 1.6, flexShrink: 0 }}>NEW</span>
            )}
          </div>
          <div style={{ height: 14, background: "var(--surface-sunken)", borderRadius: 3, overflow: "hidden" }}>
            <div style={{
              width: `${(d.amount / max) * 100}%`, height: "100%",
              background: CAT[i % CAT.length], borderRadius: 3,
              opacity: hover == null || hover === i ? 1 : 0.5, transition: "opacity .12s var(--ease)",
            }} />
          </div>
          <div className="num" style={{ fontSize: "var(--fs-sm)", textAlign: "right", minWidth: 118,
            display: "flex", gap: 8, justifyContent: "flex-end" }}>
            <span style={{ color: "var(--text)" }}>{money(d.amount)}</span>
            {d.deltaPct !== 0 && (
              <span className={d.deltaPct > 0 ? "val-neg" : "val-pos"} style={{ width: 54, textAlign: "right" }}>
                {d.deltaPct > 0 ? "▲" : "▼"} {pct(Math.abs(d.deltaPct))}
              </span>
            )}
          </div>
        </div>
      ))}
    </div>
  );
}
