import { spendByCategory } from "../data/mock";
import { moneyCompact } from "../lib/format";

// Spend is one measure (magnitude) -> a single sequential emerald, not a
// categorical rainbow. Direct amount + share labels on every row.
export default function SpendByCategory() {
  const max = Math.max(...spendByCategory.map((s) => s.amount));
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {spendByCategory.map((s) => (
        <div key={s.name} style={{ display: "flex", flexDirection: "column", gap: 7 }}>
          <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", gap: 8 }}>
            <span style={{ fontSize: "var(--fs-md)", color: "var(--text)", display: "flex", alignItems: "center", gap: 6 }}>
              {s.name}
              {s.isNew && <span className="mono" style={{ fontSize: "var(--fs-micro)", color: "var(--warn)",
                border: "1px solid var(--warn)", borderRadius: 3, padding: "0 4px" }}>NEW</span>}
            </span>
            <span className="num" style={{ fontSize: "var(--fs-md)", display: "flex", gap: 10, alignItems: "baseline" }}>
              <span style={{ color: "var(--text)", fontWeight: 600 }}>{moneyCompact(s.amount)}</span>
              <span style={{ color: "var(--text-3)", width: 30, textAlign: "right" }}>{s.sharePct}%</span>
            </span>
          </div>
          <div style={{ height: 6, background: "var(--surface-sunken)", borderRadius: 3, overflow: "hidden" }}>
            <div style={{ width: `${(s.amount / max) * 100}%`, height: "100%",
              background: "var(--accent)", borderRadius: 3 }} />
          </div>
        </div>
      ))}
    </div>
  );
}
