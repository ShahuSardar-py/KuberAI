import { moneyCompact } from "../lib/format";

export interface SpendCategoryRow { name: string; amount: number; share_pct: number; is_new: boolean; }

// Spend is one measure (magnitude) -> a single sequential emerald, not a
// categorical rainbow. Direct amount + share labels on every row.
export default function SpendByCategory({ categories }: { categories: SpendCategoryRow[] }) {
  if (categories.length === 0) {
    return <div style={{ color: "var(--text-3)", fontSize: "var(--fs-sm)" }}>No spend recorded this month yet.</div>;
  }
  const max = Math.max(...categories.map((s) => s.amount));
  return (
    <div style={{ display: "flex", flexDirection: "column", gap: 16 }}>
      {categories.map((s) => (
        <div key={s.name} style={{ display: "flex", flexDirection: "column", gap: 7 }}>
          <div style={{ display: "flex", alignItems: "baseline", justifyContent: "space-between", gap: 8 }}>
            <span style={{ fontSize: "var(--fs-md)", color: "var(--text)", display: "flex", alignItems: "center", gap: 6 }}>
              {s.name}
              {s.is_new && <span className="mono" style={{ fontSize: "var(--fs-micro)", color: "var(--warn)",
                border: "1px solid var(--warn)", borderRadius: 3, padding: "0 4px" }}>NEW</span>}
            </span>
            <span className="num" style={{ fontSize: "var(--fs-md)", display: "flex", gap: 10, alignItems: "baseline" }}>
              <span style={{ color: "var(--text)", fontWeight: 600 }}>{moneyCompact(s.amount)}</span>
              <span style={{ color: "var(--text-3)", width: 30, textAlign: "right" }}>{s.share_pct}%</span>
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
